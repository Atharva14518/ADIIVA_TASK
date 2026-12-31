"""Phase 1, Bug 4: Topic matching with canonicalization."""
import unittest
from app.pipeline import resolve


class TopicMatching(unittest.TestCase):
    """Test topic resolution handles plurals, synonyms, misspellings."""
    
    def test_plurals_resolve_to_same(self):
        """volcano and volcanoes should resolve to same topic."""
        self.assertEqual(resolve('volcano'), resolve('volcanoes'))
    
    def test_synonyms_resolve(self):
        """cow and cattle should resolve to same topic."""
        self.assertEqual(resolve('cow'), resolve('cattle'))
        self.assertEqual(resolve('cows'), resolve('cattle'))
    
    def test_misspellings_fuzzy_match(self):
        """Common misspellings should fuzzy match."""
        # Note: Godzilla is probably not in SOURCES, but should still resolve
        self.assertEqual(resolve('Godzila'), resolve('Godzilla'))
        # Eiffel tower misspelling
        # Note: May need to add to ALIASES if not already
    
    def test_ambiguous_names_distinguish(self):
        """Mercury should distinguish planet vs element."""
        # Mercury with no context defaults to planet
        planet = resolve('Mercury')
        element = resolve('Mercury element')
        quicksilver = resolve('quicksilver')
        
        self.assertNotEqual(planet, element, 
                           "Mercury planet and element should be distinct")
        self.assertEqual(element, quicksilver,
                        "Mercury element and quicksilver should match")
    
    def test_the_prefix_ignored(self):
        """'the moon' should resolve to 'Moon'."""
        self.assertEqual(resolve('the moon'), resolve('moon'))
        self.assertEqual(resolve('the Moon'), resolve('Moon'))
