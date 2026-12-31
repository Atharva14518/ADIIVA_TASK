"""Phase 1, Bug 2: Semantic duplicate detection tests."""
import os
import unittest
from unittest.mock import patch
from app.pipeline import similar


class SemanticDuplicates(unittest.TestCase):
    """Test that semantic duplicates are caught, not just token overlap."""
    
    def test_paraphrase_duplicates_detected(self):
        """Octopuses have three hearts vs Octopus hearts: three of them."""
        fact1 = {
            'id': 'fact1',
            'text': 'Octopuses have three hearts.',
            'topic': 'Octopus'
        }
        fact2 = {
            'id': 'fact2', 
            'text': 'Octopus hearts: three of them.',
            'topic': 'Octopus'
        }
        
        # Mock LLM judge to return True (they are duplicates)
        with patch('app.models.llm_duplicate_judge', return_value=True):
            self.assertTrue(similar(fact1, fact2), 
                           "Should detect semantic duplicates")
    
    def test_number_changed_not_duplicate(self):
        """Changed numbers should NOT be duplicates."""
        fact1 = {'id': 'f1', 'text': 'Octopuses have three hearts.', 'topic': 'Octopus'}
        fact2 = {'id': 'f2', 'text': 'Octopuses have eight hearts.', 'topic': 'Octopus'}
        
        # Mock LLM to return False (different numbers)
        with patch('app.models.llm_duplicate_judge', return_value=False):
            self.assertFalse(similar(fact1, fact2), 
                            "Different numbers = different facts")
    
    def test_reversed_comparison_not_duplicate(self):
        """Reversed comparisons should NOT be duplicates."""
        fact1 = {'id': 'f1', 'text': 'Venus is hotter than Mercury.', 'topic': 'Venus'}
        fact2 = {'id': 'f2', 'text': 'Mercury is hotter than Venus.', 'topic': 'Venus'}
        
        # Mock LLM to return False (reversed comparison)
        with patch('app.models.llm_duplicate_judge', return_value=False):
            self.assertFalse(similar(fact1, fact2),
                            "Reversed comparison = different fact")
    
    def test_high_token_overlap_still_duplicate(self):
        """High token overlap (>0.7) should be duplicate without LLM."""
        fact1 = {'id': 'f1', 'text': 'Venus takes longer to turn once than to go around the Sun.'}
        fact2 = {'id': 'f2', 'text': 'Venus turn takes longer than go around Sun.'}
        # This has >70% overlap, should work without LLM
        self.assertTrue(similar(fact1, fact2),
                       "High token overlap should detect duplicates")
