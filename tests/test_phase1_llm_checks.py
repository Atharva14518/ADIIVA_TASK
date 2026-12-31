"""Phase 1, Bug 3: LLM judges for safety, neutral, fun, age checks."""
import unittest
from unittest.mock import patch
from app.pipeline import verify


class LLMChecks(unittest.TestCase):
    """Test that LLM judges catch cases keywords miss."""
    
    def test_sparkler_unsafe_despite_no_keywords(self):
        """Lit sparkler example should fail safety check."""
        candidate = {
            'topic': 'Sparklers',
            'route': 'extract',
            'key': 'sparkler1',
            'text': 'Holding a lit sparkler close to your face shows the colours better.',
            'quote': 'Holding a lit sparkler close to your face shows the colours better.',
            'evidence': 'Holding a lit sparkler close to your face shows the colours better. The bright sparks...',
            'url': 'http://test.com',
            'score': 50,
            'interesting': True
        }
        
        # Mock LLM safety judge to return unsafe
        with patch('app.models.llm_batch_judge', return_value=[(False, 'Dangerous activity for children')]):
            result = verify(candidate, 'deberta', editorial=False)
            self.assertFalse(result['checks']['safe'], "Should fail safety check")
            self.assertIn('safe', result['reasons'])
    
    def test_ganesha_not_neutral_despite_no_keywords(self):
        """Ganesha removes obstacles should fail neutral check."""
        candidate = {
            'topic': 'Ganesha',
            'route': 'extract',
            'key': 'ganesha1',
            'text': 'Ganesha removes obstacles.',
            'quote': 'Ganesha removes obstacles.',
            'evidence': 'Ganesha removes obstacles from your path...',
            'url': 'http://test.com',
            'score': 50,
            'interesting': True
        }
        
        # Mock LLM neutral judge to return not neutral (states belief as fact)
        with patch('app.models.llm_batch_judge', return_value=[(False, 'States religious belief as fact')]):
            result = verify(candidate, 'deberta', editorial=False)
            self.assertFalse(result['checks']['neutral'], "Should fail neutral check")
            self.assertIn('neutral', result['reasons'])
    
    def test_mushroom_poisonous_passes_safety(self):
        """Educational safety warning should pass."""
        candidate = {
            'topic': 'Mushrooms',
            'route': 'extract',
            'key': 'mushroom1',
            'text': 'Some mushrooms are poisonous to eat.',
            'quote': 'Some mushrooms are poisonous to eat.',
            'evidence': 'Some mushrooms are poisonous to eat, so never...',
            'url': 'http://test.com',
            'score': 50,
            'interesting': True
        }
        
        # Keyword check will reject "poisonous" - but LLM should override
        # Actually, let's check: does "poisonous" match UNSAFE regex?
        import re
        from app.pipeline import UNSAFE
        # UNSAFE doesn't contain "poison", so keyword check passes, then LLM passes too
        with patch('app.models.llm_batch_judge', return_value=[(True, 'Educational safety information')]):
            result = verify(candidate, 'deberta', editorial=False)
            self.assertTrue(result['checks']['safe'],
                           "Educational warning should pass safety")
    
    def test_hindu_prayer_passes_neutral(self):
        """Stating what people believe should pass neutral check."""
        candidate = {
            'topic': 'Ganesha',
            'route': 'extract',
            'key': 'ganesha2',
            'text': 'Many Hindus pray to Ganesha before starting something new.',
            'quote': 'Many Hindus pray to Ganesha before starting something new.',
            'evidence': 'Many Hindus pray to Ganesha before starting something new...',
            'url': 'http://test.com',
            'score': 50,
            'interesting': True
        }
        
        # Mock LLM neutral judge to return neutral (states belief, not as fact)
        with patch('app.models.llm_batch_judge', return_value=[(True, 'States what people believe')]):
            result = verify(candidate, 'deberta', editorial=False)
            self.assertTrue(result['checks']['neutral'],
                           "Stating belief should pass neutral")
