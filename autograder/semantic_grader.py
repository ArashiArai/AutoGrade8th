# autograder/semantic_grader.py
"""Semantic grading using sentence transformers for meaning-based scoring"""

import logging
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

logger = logging.getLogger(__name__)

# Load model once at module level (not inside function)
_model = None


def load_model():
    """
    Load sentence-transformer model once and cache it.
    Uses all-MiniLM-L6-v2: 80MB, CPU-friendly, ~0.5s per embedding.
    """
    global _model
    if _model is None:
        logger.info("Loading sentence-transformer model (all-MiniLM-L6-v2)...")
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer('all-MiniLM-L6-v2')
        logger.info("Model loaded successfully")
    return _model


def compute_embedding(text):
    """
    Compute embedding vector for given text.
    
    Args:
        text: str, input text to embed
    
    Returns:
        numpy.ndarray: embedding vector (384 dimensions), or None if text is empty
    """
    if not text or not text.strip():
        logger.warning("Empty text provided for embedding")
        return None
    
    # Normalize text
    normalized_text = text.strip().lower()
    
    # Load model and compute embedding
    model = load_model()
    
    import time
    start_time = time.time()
    embedding = model.encode(normalized_text, convert_to_numpy=True)
    elapsed = time.time() - start_time
    
    logger.debug(f"Computed embedding in {elapsed:.3f}s for text length {len(normalized_text)}")
    
    return embedding


def compute_semantic_score(student_text, model_answer_embedding):
    """
    Compute semantic similarity score between student answer and model answer.
    
    Args:
        student_text: str, student's corrected answer text
        model_answer_embedding: numpy.ndarray, pre-computed embedding of model answer
    
    Returns:
        float: similarity score between 0.0 and 1.0
    """
    if not student_text or not student_text.strip():
        logger.warning("Empty student text for semantic scoring")
        return 0.0
    
    if model_answer_embedding is None:
        logger.error("Model answer embedding is None")
        return 0.0
    
    # Compute student embedding
    student_embedding = compute_embedding(student_text)
    
    if student_embedding is None:
        return 0.0
    
    # Reshape for sklearn cosine_similarity (expects 2D arrays)
    student_emb_2d = student_embedding.reshape(1, -1)
    model_emb_2d = model_answer_embedding.reshape(1, -1)
    
    # Compute cosine similarity
    similarity = cosine_similarity(student_emb_2d, model_emb_2d)[0][0]
    
    # Clamp to [0.0, 1.0] (cosine similarity can be slightly negative due to floating point)
    similarity = max(0.0, min(1.0, float(similarity)))
    
    logger.info(f"Semantic similarity: {similarity:.4f}")
    
    return similarity