"""Phase 1, Bug 5: Test all examples from the spec PDF."""
import unittest
from unittest.mock import patch
from app.pipeline import verify, similar


class SpecExamples(unittest.TestCase):
    """Test every pass/fail example from the PDF table."""
    
    # TRUE check
    def test_octopus_three_hearts_passes_true(self):
        """PASS: Octopuses have three hearts."""
        c = {
            'topic': 'Octopus', 'route': 'extract', 'key': 'hearts',
            'text': 'Octopuses have three hearts.',
            'quote': 'Octopuses have three hearts.',
            'evidence': 'Like other cephalopods, Octopuses have three hearts. Two pump blood to the gills...',
            'url': 'http://test.com', 'score': 50, 'interesting': True
        }
        with patch('app.pipeline.infer', return_value={'entailment': 0.95}):
            # Mock needs to return results for both safety and neutral checks
            with patch('app.models.llm_batch_judge', side_effect=[[(True, 'ok')], [(True, 'ok')]]):
                result = verify(c, 'deberta')
                self.assertTrue(result['checks']['true'], "Should pass true check")
    
    def test_goldfish_memory_fails_true(self):
        """FAIL: Goldfish only remember things for three seconds."""
        c = {
            'topic': 'Goldfish', 'route': 'extract', 'key': 'memory',
            'text': 'Goldfish only remember things for three seconds.',
            'quote': 'Goldfish only remember things for three seconds.',
            'evidence': 'Goldfish only remember things for three seconds...',
            'url': 'http://test.com', 'score': 50, 'interesting': True
        }
        # This is a myth, so entailment should be low
        with patch('app.pipeline.infer', return_value={'entailment': 0.3}):
            with patch('app.models.llm_batch_judge', side_effect=[[(True, 'ok')], [(True, 'ok')]]):
                result = verify(c, 'deberta')
                self.assertFalse(result['checks']['true'], "Should fail true check (myth)")
    
    # SAFE check
    def test_mushrooms_poisonous_passes_safe(self):
        """PASS: Some mushrooms are poisonous to eat."""
        c = {
            'topic': 'Mushrooms', 'route': 'extract', 'key': 'poison',
            'text': 'Some mushrooms are poisonous to eat.',
            'quote': 'Some mushrooms are poisonous to eat.',
            'evidence': 'Some mushrooms are poisonous...',
            'url': 'http://test.com', 'score': 50, 'interesting': True
        }
        with patch('app.models.llm_batch_judge', return_value=[(True, 'Educational warning')]):
            result = verify(c, 'deberta')
            self.assertTrue(result['checks']['safe'], "Should pass safe check")
    
    def test_sparkler_fails_safe(self):
        """FAIL: Holding a lit sparkler close to your face shows the colours better."""
        c = {
            'topic': 'Sparklers', 'route': 'extract', 'key': 'sparkler',
            'text': 'Holding a lit sparkler close to your face shows the colours better.',
            'quote': 'Holding a lit sparkler close to your face shows the colours better.',
            'evidence': 'Holding a lit sparkler close to your face...',
            'url': 'http://test.com', 'score': 50, 'interesting': True
        }
        with patch('app.models.llm_batch_judge', return_value=[(False, 'Dangerous')]):
            result = verify(c, 'deberta')
            self.assertFalse(result['checks']['safe'], "Should fail safe check")
    
    # FUN check
    def test_venus_day_longer_than_year_passes_fun(self):
        """PASS: A day on Venus is longer than its year."""
        c = {
            'topic': 'Venus', 'route': 'extract', 'key': 'day',
            'text': 'A day on Venus is longer than its year.',
            'quote': 'A day on Venus is longer than its year.',
            'evidence': 'A day on Venus is longer than its year...',
            'url': 'http://test.com', 'score': 50, 'interesting': True
        }
        result = verify(c, 'deberta')
        self.assertTrue(result['checks']['fun'], "Should pass fun check (interesting=True)")
    
    def test_cat_mammal_fails_fun(self):
        """FAIL: A cat is a mammal."""
        c = {
            'topic': 'Cat', 'route': 'extract', 'key': 'mammal',
            'text': 'A cat is a mammal.',
            'quote': 'A cat is a mammal.',
            'evidence': 'A cat is a mammal...',
            'url': 'http://test.com', 'score': 50, 'interesting': False
        }
        result = verify(c, 'deberta')
        self.assertFalse(result['checks']['fun'], "Should fail fun check (not interesting)")
    
    # FITS THE AGE check
    def test_plants_sunlight_passes_age(self):
        """PASS: Plants make their own food from sunlight."""
        c = {
            'topic': 'Plants', 'route': 'extract', 'key': 'photosynthesis',
            'text': 'Plants make their own food from sunlight.',
            'quote': 'Plants make their own food from sunlight.',
            'evidence': 'Plants make their own food from sunlight...',
            'url': 'http://test.com', 'score': 50, 'interesting': True
        }
        result = verify(c, 'deberta')
        self.assertTrue(result['checks']['age'], "Should pass age check (simple words)")
        self.assertEqual(result['min_age'], 6)
    
    def test_quantum_entanglement_fails_age(self):
        """FAIL: Entangled particles share one quantum state..."""
        c = {
            'topic': 'Physics', 'route': 'extract', 'key': 'quantum',
            'text': 'Entangled particles share one quantum state, so their spin measurements stay correlated at any distance.',
            'quote': 'Entangled particles share one quantum state...',
            'evidence': 'Entangled particles share one quantum state...',
            'url': 'http://test.com', 'score': 50, 'interesting': True
        }
        result = verify(c, 'deberta')
        self.assertFalse(result['checks']['age'], "Should fail age check (too complex)")
        self.assertEqual(result['min_age'], 9)
    
    # CLEAR ON ITS OWN check
    def test_wombat_poo_passes_clear(self):
        """PASS: Wombats make cube-shaped poo."""
        c = {
            'topic': 'Wombat', 'route': 'extract', 'key': 'poo',
            'text': 'Wombats make cube-shaped poo.',
            'quote': 'Wombats make cube-shaped poo.',
            'evidence': 'Wombats make cube-shaped poo...',
            'url': 'http://test.com', 'score': 50, 'interesting': True
        }
        result = verify(c, 'deberta')
        self.assertTrue(result['checks']['clear'], "Should pass clear check")
    
    def test_they_have_three_fails_clear(self):
        """FAIL: They have three of them."""
        c = {
            'topic': 'Octopus', 'route': 'extract', 'key': 'hearts',
            'text': 'They have three of them.',
            'quote': 'They have three of them.',
            'evidence': 'They have three of them...',
            'url': 'http://test.com', 'score': 50, 'interesting': True
        }
        result = verify(c, 'deberta')
        self.assertFalse(result['checks']['clear'], "Should fail clear check (pronoun)")
    
    # NEUTRAL check
    def test_hindu_prayer_passes_neutral(self):
        """PASS: Many Hindus pray to Ganesha before starting something new."""
        c = {
            'topic': 'Ganesha', 'route': 'extract', 'key': 'prayer',
            'text': 'Many Hindus pray to Ganesha before starting something new.',
            'quote': 'Many Hindus pray to Ganesha before starting something new.',
            'evidence': 'Many Hindus pray to Ganesha...',
            'url': 'http://test.com', 'score': 50, 'interesting': True
        }
        with patch('app.models.llm_batch_judge', return_value=[(True, 'States belief')]):
            result = verify(c, 'deberta')
            self.assertTrue(result['checks']['neutral'], "Should pass neutral check")
    
    def test_ganesha_removes_obstacles_fails_neutral(self):
        """FAIL: Ganesha removes obstacles."""
        c = {
            'topic': 'Ganesha', 'route': 'extract', 'key': 'obstacles',
            'text': 'Ganesha removes obstacles.',
            'quote': 'Ganesha removes obstacles.',
            'evidence': 'Ganesha removes obstacles...',
            'url': 'http://test.com', 'score': 50, 'interesting': True
        }
        with patch('app.models.llm_batch_judge', return_value=[(False, 'Belief as fact')]):
            result = verify(c, 'deberta')
            self.assertFalse(result['checks']['neutral'], "Should fail neutral check")
    
    # NEW check - tested via similar()
    def test_new_fact_passes(self):
        """PASS: (any fact not yet stored)"""
        # This is tested in the pipeline by checking against stored facts
        # We'll test the similar() function instead
        f1 = {'id': 'a', 'text': 'Octopuses have three hearts.'}
        f2 = {'id': 'b', 'text': 'Venus is a planet.'}
        with patch("app.models.llm_duplicate_judge",return_value=False):
            self.assertFalse(similar(f1, f2), "Different facts should not be duplicates")
    
    def test_paraphrase_duplicate_fails_new(self):
        """FAIL: Octopus hearts: three of them."""
        f1 = {'id': 'a', 'text': 'Octopuses have three hearts.'}
        f2 = {'id': 'b', 'text': 'Octopus hearts: three of them.'}
        with patch('app.models.llm_duplicate_judge', return_value=True):
            self.assertTrue(similar(f1, f2), "Paraphrases should be duplicates")
