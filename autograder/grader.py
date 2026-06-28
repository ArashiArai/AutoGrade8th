# autograder/grader.py
"""Grading functions with robust tokenization and semantic similarity"""

import re
import logging
from nltk.stem import PorterStemmer

logger = logging.getLogger(__name__)

# Initialize stemmer once at module level
_stemmer = PorterStemmer()


def _check_hyphenated_keyword(keyword, student_tokens_list, window=3):
    """
    Check if a hyphenated keyword appears in student text.
    For "real-world", checks if "real" and "world" appear within 3 tokens of each other.
    
    Args:
        keyword: str, hyphenated keyword like "real-world"
        student_tokens_list: list, ordered list of student tokens
        window: int, maximum distance between parts
    
    Returns:
        bool: True if both parts found within window
    """
    parts = keyword.split('-')
    if len(parts) != 2:
        return False
    
    part1, part2 = parts[0].lower(), parts[1].lower()
    
    # Find all positions of part1
    for i, token in enumerate(student_tokens_list):
        if token.lower() == part1:
            # Check if part2 appears within window
            for j in range(max(0, i - window), min(len(student_tokens_list), i + window + 1)):
                if student_tokens_list[j].lower() == part2:
                    return True
    return False


def grade_text(student_text, expected_keywords):
    """
    Grade student answer text against expected keywords with stemming.
    Uses robust tokenization and handles hyphenated keywords.
    
    Args:
        student_text: str, the student's answer text (after OCR and correction)
        expected_keywords: list or set, keywords to match against (from teacher's question)
    
    Returns:
        tuple: (score: float, matched: set, missing: set)
            - score: percentage of keywords matched (0.0 to 1.0)
            - matched: set of keywords found in student text
            - missing: set of keywords not found in student text
    """
    # Normalize keywords to lowercase
    keywords = [kw.strip().lower() for kw in expected_keywords if kw.strip()]
    
    if not keywords:
        logger.warning("No keywords provided for grading")
        return 0.0, set(), set()
    
    if not student_text or not student_text.strip():
        logger.warning("Empty student text provided")
        return 0.0, set(), set(keywords)
    
    # ROBUST TOKENIZATION: Extract alphabetic sequences
    student_tokens_list = re.findall(r'[a-zA-Z]{2,}', student_text.lower())
    
    logger.debug(f"Extracted {len(student_tokens_list)} tokens from student text")
    logger.debug(f"Student tokens (first 20): {student_tokens_list[:20]}")
    
    # Stem student tokens for matching
    student_words_stemmed = set(_stemmer.stem(word) for word in student_tokens_list)
    
    matched = set()
    missing = set()
    
    for keyword in keywords:
        # Check for hyphenated keywords first
        if '-' in keyword:
            if _check_hyphenated_keyword(keyword, student_tokens_list):
                matched.add(keyword)
                logger.debug(f"Matched hyphenated keyword: '{keyword}'")
            else:
                missing.add(keyword)
        else:
            # Stem the keyword and check if it matches any stemmed student word
            keyword_stemmed = _stemmer.stem(keyword)
            if keyword_stemmed in student_words_stemmed:
                matched.add(keyword)
                logger.debug(f"Matched keyword: '{keyword}' (stem: '{keyword_stemmed}')")
            else:
                missing.add(keyword)
    
    score = len(matched) / len(keywords) if keywords else 0.0
    
    logger.info(f"Keyword grading: {len(matched)}/{len(keywords)} matched ({score:.2%})")
    logger.debug(f"Matched keywords: {sorted(matched)}")
    logger.debug(f"Missing keywords: {sorted(missing)}")
    
    return score, matched, missing


def grade_text_combined(student_text, expected_keywords, model_answer_embedding, 
                        keyword_weight=0.4, semantic_weight=0.6):
    """
    Combined grading using both keyword matching and semantic similarity.
    
    Args:
        student_text: str, student's corrected answer text
        expected_keywords: list, keywords from teacher's question
        model_answer_embedding: numpy.ndarray, pre-computed embedding of model answer
        keyword_weight: float, weight for keyword score (default: 0.4)
        semantic_weight: float, weight for semantic score (default: 0.6)
    
    Returns:
        tuple: (final_score, keyword_score, semantic_score, matched, missing)
            - final_score: weighted combination (0.0-1.0)
            - keyword_score: keyword matching score (0.0-1.0)
            - semantic_score: semantic similarity score (0.0-1.0)
            - matched: set of matched keywords
            - missing: set of missing keywords
    """
    logger.info(f"Combined grading with weights: keyword={keyword_weight}, semantic={semantic_weight}")
    
    # Phase 1: Keyword matching
    keyword_score, matched, missing = grade_text(student_text, expected_keywords)
    
    # Phase 2: Semantic similarity
    from .semantic_grader import compute_semantic_score
    semantic_score = compute_semantic_score(student_text, model_answer_embedding)
    
    # Combine scores
    final_score = (keyword_weight * keyword_score) + (semantic_weight * semantic_score)
    
    logger.info(f"Combined grading complete:")
    logger.info(f"  Keyword score: {keyword_score:.2%}")
    logger.info(f"  Semantic score: {semantic_score:.2%}")
    logger.info(f"  Final score: {final_score:.2%}")
    
    return final_score, keyword_score, semantic_score, matched, missing