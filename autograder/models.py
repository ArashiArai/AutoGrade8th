# autograder/models.py
# autograder/models.py
from django.db import models
from django.utils import timezone
from django.contrib.auth.models import User

class TeacherQuestion(models.Model):
    """Teacher-created questions with keywords for grading"""
    question_id = models.CharField(max_length=100, unique=True)
    question_text = models.TextField()
    expected_keywords = models.TextField(help_text="Comma-separated keywords")
    model_answer = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)
    
    # Phase 2: Semantic grading weights and embeddings
    keyword_weight = models.FloatField(default=0.4, help_text="Weight for keyword matching score (0.0-1.0)")
    semantic_weight = models.FloatField(default=0.6, help_text="Weight for semantic similarity score (0.0-1.0)")
    model_answer_embedding = models.TextField(null=True, blank=True, help_text="Pre-computed embedding of model answer (JSON)")
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = "Teacher Question"
        verbose_name_plural = "Teacher Questions"
    
    def get_expected_keywords(self):
        """Convert stored keywords string to list of normalized keywords"""
        return [kw.strip().lower() for kw in self.expected_keywords.split(',') if kw.strip()]
    
    def get_embedding(self):
        """Deserialize stored embedding from JSON string to numpy array"""
        if not self.model_answer_embedding:
            return None
        try:
            import json
            import numpy as np
            embedding_list = json.loads(self.model_answer_embedding)
            return np.array(embedding_list)
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Failed to deserialize embedding: {e}")
            return None
    
    def __str__(self):
        return f"{self.question_id}: {self.question_text[:50]}..."

class Student(models.Model):
    """Links a Django User account to student-specific data"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='student_profile')
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Student"
        verbose_name_plural = "Students"

    def __str__(self):
        return self.user.username

class StudentAnswer(models.Model):
    """Student answer submissions (optional - for storing results)"""
    question = models.ForeignKey(TeacherQuestion, on_delete=models.CASCADE, null=True, blank=True)
    question_id_ref = models.CharField(max_length=100, blank=True)  # Store question_id if question is deleted
    student_name = models.CharField(max_length=200, blank=True)
    student_account = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='answers')
    extracted_text = models.TextField()
    marks = models.FloatField(default=0.0)
    matched_keywords = models.TextField(blank=True)  # JSON string
    missing_keywords = models.TextField(blank=True)  # JSON string
    uploaded_image = models.ImageField(upload_to='student_answers/', null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    
    # Phase 2: Separate scores for keyword and semantic grading
    keyword_score = models.FloatField(default=0.0, help_text="Score from keyword matching (0.0-100.0)")
    semantic_score = models.FloatField(default=0.0, help_text="Score from semantic similarity (0.0-100.0)")
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Answer by {self.student_name or 'Anonymous'} - {self.created_at}"