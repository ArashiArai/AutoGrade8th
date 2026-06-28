# autograder/views.py
import os
import logging
from django.http import JsonResponse
from django.shortcuts import render, redirect
from django.views.decorators.csrf import csrf_exempt
from django.core.files.storage import default_storage
from django.contrib.auth.decorators import user_passes_test
from .models import TeacherQuestion, StudentAnswer
from .ocr_engine import run_ocr
from .text_correction import correct_text
from .grader import grade_text_combined

logger = logging.getLogger(__name__)


# ==================== STUDENT GRADING API ====================

@csrf_exempt
def grade_answer(request):
    """
    Student submits image + question_id → OCR → Correct → Grade → Save → Return result
    """
    # Step 1: Validate request
    if request.method != 'POST':
        return JsonResponse({"error": "POST request required"}, status=400)
    
    if not request.FILES.get('image'):
        return JsonResponse({"error": "Image file required"}, status=400)
    
    question_id = request.POST.get('question_id', '').strip()
    if not question_id:
        return JsonResponse({"error": "question_id is required"}, status=400)
    
    logger.info(f"Grading request received for question_id: '{question_id}'")
    
    # Step 2: Fetch TeacherQuestion from database
    try:
        teacher_question = TeacherQuestion.objects.get(question_id=question_id)
        expected_keywords = teacher_question.get_expected_keywords()
        logger.info(f"Question found: {teacher_question.question_text[:80]}... ({len(expected_keywords)} keywords)")
    except TeacherQuestion.DoesNotExist:
        logger.error(f"Question with ID '{question_id}' not found in database")
        return JsonResponse({
            "error": f"Question '{question_id}' not found",
            "message": "Please select a valid question from the dropdown"
        }, status=404)
    
    # Step 3: Save uploaded image to temp path
    image = request.FILES['image']
    filename = f"temp_{image.name}"
    saved_path = default_storage.save(filename, image)
    full_path = default_storage.path(saved_path)
    logger.debug(f"Image saved to: {full_path}")
    
    try:
        # Step 4: Run OCR with preprocessing and confidence filtering
        logger.info("Running OCR with preprocessing pipeline...")
        extracted_text, low_confidence_count = run_ocr(full_path)
        logger.info(f"OCR complete: extracted {len(extracted_text.split())} tokens, {low_confidence_count} low-confidence")
        logger.debug(f"Extracted text preview: {extracted_text[:200]}...")
        
        # Step 5: Correct text using SymSpell with domain vocabulary
        logger.info("Correcting text with SymSpell...")
        corrected_text = correct_text(extracted_text, domain_vocab=expected_keywords)
        logger.info(f"Text correction complete: {len(corrected_text.split())} tokens")
        logger.debug(f"Corrected text preview: {corrected_text[:200]}...")
        
        # Step 6: Get or compute model answer embedding
        model_answer_embedding = teacher_question.get_embedding()
        
        if model_answer_embedding is None:
            # Old question without embedding - compute it now
            logger.warning(f"Question '{question_id}' has no embedding. Computing on-the-fly...")
            from .semantic_grader import compute_embedding
            import json
            
            model_answer_embedding = compute_embedding(teacher_question.model_answer)
            if model_answer_embedding is not None:
                # Save it for future use
                teacher_question.model_answer_embedding = json.dumps(model_answer_embedding.tolist())
                teacher_question.save()
                logger.info(f"Saved embedding for question '{question_id}'")
        
        # Step 7: Grade using combined keyword + semantic scoring
        logger.info("Grading student answer with combined scoring...")
        final_score, keyword_score, semantic_score, matched, missing = grade_text_combined(
            corrected_text,
            expected_keywords,
            model_answer_embedding,
            keyword_weight=teacher_question.keyword_weight,
            semantic_weight=teacher_question.semantic_weight
        )
        
        grade_percentage = round(final_score * 100, 2)
        keyword_percentage = round(keyword_score * 100, 2)
        semantic_percentage = round(semantic_score * 100, 2)
        
        logger.info(f"Grading complete: {grade_percentage}% (keyword: {keyword_percentage}%, semantic: {semantic_percentage}%)")
        
        # Step 8: Save to StudentAnswer model
        student_name = request.POST.get('student_name', '').strip() or 'Anonymous'
        student_answer = StudentAnswer.objects.create(
            question=teacher_question,
            question_id_ref=question_id,
            student_name=student_name,
            extracted_text=extracted_text,
            marks=grade_percentage,
            matched_keywords=','.join(sorted(matched)),
            missing_keywords=','.join(sorted(missing)),
            keyword_score=keyword_percentage,
            semantic_score=semantic_percentage
        )
        logger.info(f"Saved StudentAnswer record (ID: {student_answer.id})")
        
        # Step 9: Calculate OCR warning
        total_tokens = len(extracted_text.split())
        ocr_warning = False
        if total_tokens > 0:
            low_confidence_percentage = (low_confidence_count / (total_tokens + low_confidence_count)) * 100
            ocr_warning = low_confidence_percentage > 20
            logger.debug(f"OCR confidence: {low_confidence_percentage:.1f}% low-confidence tokens")
        
        # Step 10: Return clean JSON response
        response_data = {
            "success": True,
            "grade": grade_percentage,
            "keyword_score": keyword_percentage,
            "semantic_score": semantic_percentage,
            "keyword_weight": teacher_question.keyword_weight,
            "semantic_weight": teacher_question.semantic_weight,
            "corrected_text": corrected_text,
            "matched": sorted(list(matched)),
            "missing": sorted(list(missing)),
            "question_id": question_id,
            "total_keywords": len(expected_keywords),
            "matched_count": len(matched),
            "ocr_warning": ocr_warning,
            "ocr_warning_message": "OCR confidence was low. Results may be less accurate." if ocr_warning else None
        }
        
        logger.info(f"Grading complete for question '{question_id}': {grade_percentage}%")
        return JsonResponse(response_data)
    
    except Exception as e:
        import traceback
        logger.error(f"Error during grading: {str(e)}")
        logger.error(traceback.format_exc())
        
        return JsonResponse({
            "error": "An error occurred during grading",
            "message": str(e)
        }, status=500)
    
    finally:
        # Step 10: Cleanup temp file
        if os.path.exists(full_path):
            try:
                os.remove(full_path)
                logger.debug(f"Cleaned up temp file: {full_path}")
            except Exception as e:
                logger.warning(f"Failed to cleanup temp file: {e}")


# ==================== TEACHER INTERFACES ====================

@user_passes_test(lambda u: u.is_staff)
def teacher_dashboard(request):
    """Display all teacher questions"""
    questions = TeacherQuestion.objects.all().order_by('-created_at')
    return render(request, 'teacher/dashboard.html', {
        'questions': questions
    })


@user_passes_test(lambda u: u.is_staff)
def add_teacher_question(request):
    """Add or edit a teacher question"""
    success_message = None
    error_message = None
    
    if request.method == 'POST':
        question_id = request.POST.get('question_id', '').strip()
        question_text = request.POST.get('question_text', '').strip()
        expected_keywords = request.POST.get('expected_keywords', '').strip()
        model_answer = request.POST.get('model_answer', '').strip()
        
        if not question_id:
            error_message = "Question ID is required!"
        elif not question_text:
            error_message = "Question text is required!"
        elif not expected_keywords:
            error_message = "Expected keywords are required!"
        elif not model_answer:
            error_message = "Model answer is required!"
        else:
            try:
                # Create or update question
                question, created = TeacherQuestion.objects.update_or_create(
                    question_id=question_id,
                    defaults={
                        'question_text': question_text,
                        'expected_keywords': expected_keywords,
                        'model_answer': model_answer
                    }
                )
                
                # Compute and store model answer embedding
                from .semantic_grader import compute_embedding
                import json
                
                logger.info(f"Computing embedding for question '{question_id}'...")
                embedding = compute_embedding(question.model_answer)
                
                if embedding is not None:
                    question.model_answer_embedding = json.dumps(embedding.tolist())
                    question.save()
                    logger.info(f"Embedding computed and saved for question '{question_id}'")
                else:
                    logger.warning(f"Failed to compute embedding for question '{question_id}'")
                
                # Parse and show keywords for confirmation
                parsed_keywords = question.get_expected_keywords()
                
                success_message = f" Question '{question_id}' {'created' if created else 'updated'} successfully!"
                success_message += f"\n Parsed {len(parsed_keywords)} keywords: {', '.join(parsed_keywords[:10])}"
                if len(parsed_keywords) > 10:
                    success_message += f" ... (+{len(parsed_keywords) - 10} more)"
                
                logger.info(f"Teacher question saved: {question_id} ({len(parsed_keywords)} keywords)")
                
            except Exception as e:
                error_message = f"Error saving question: {str(e)}"
    
    # GET request or after POST - show form
    questions = TeacherQuestion.objects.all()
    return render(request, 'teacher/add_question.html', {
        'questions': questions,
        'success_message': success_message,
        'error_message': error_message
    })


@user_passes_test(lambda u: u.is_staff)
def delete_teacher_question(request, question_id):
    """Delete a teacher question"""
    try:
        question = TeacherQuestion.objects.get(question_id=question_id)
        question.delete()
        logger.info(f"Deleted question: {question_id}")
    except TeacherQuestion.DoesNotExist:
        logger.warning(f"Question not found: {question_id}")
    
    return redirect('teacher_dashboard')


@user_passes_test(lambda u: u.is_staff)
def question_analytics(request, question_id):
    """Display detailed analytics for a specific question"""
    from django.db.models import Avg, Max, Min
    from collections import Counter
    
    # Get the question
    try:
        teacher_question = TeacherQuestion.objects.get(question_id=question_id)
    except TeacherQuestion.DoesNotExist:
        logger.error(f"Question '{question_id}' not found for analytics")
        return redirect('teacher_dashboard')
    
    # Query 1: All submissions for this question
    submissions = StudentAnswer.objects.filter(
        question__question_id=question_id
    ).order_by('-created_at')
    
    # Query 2: Score distribution statistics
    total_submissions = submissions.count()
    
    if total_submissions > 0:
        stats_agg = submissions.aggregate(
            avg_score=Avg('marks'),
            max_score=Max('marks'),
            min_score=Min('marks')
        )
        
        avg_score = stats_agg['avg_score'] or 0
        highest = stats_agg['max_score'] or 0
        lowest = stats_agg['min_score'] or 0
        
        # Count passing/failing
        passing_count = submissions.filter(marks__gte=70).count()
        failing_count = total_submissions - passing_count
        passing_percentage = (passing_count / total_submissions) * 100 if total_submissions > 0 else 0
        failing_percentage = (failing_count / total_submissions) * 100 if total_submissions > 0 else 0
    else:
        avg_score = 0
        highest = 0
        lowest = 0
        passing_count = 0
        failing_count = 0
        passing_percentage = 0
        failing_percentage = 0
    
    # Query 3: Most missed keywords
    all_missing = []
    for submission in submissions:
        if submission.missing_keywords and submission.missing_keywords.strip():
            # Split and clean keywords
            keywords = [k.strip() for k in submission.missing_keywords.split(',') if k.strip()]
            all_missing.extend(keywords)
    
    # Count and get top 5
    most_missed = Counter(all_missing).most_common(5)
    
    # Calculate percentage for each missed keyword
    most_missed_with_percentage = []
    for keyword, count in most_missed:
        percentage = (count / total_submissions) * 100 if total_submissions > 0 else 0
        most_missed_with_percentage.append({
            'keyword': keyword,
            'count': count,
            'percentage': round(percentage, 1)
        })
    
    logger.info(f"Analytics loaded for question '{question_id}': {total_submissions} submissions, avg {avg_score:.1f}%")
    
    return render(request, 'teacher/analytics.html', {
        'question': teacher_question,
        'submissions': submissions,
        'stats': {
            'total': total_submissions,
            'average': round(avg_score, 1),
            'highest': round(highest, 1),
            'lowest': round(lowest, 1),
            'passing': passing_count,
            'failing': failing_count,
            'passing_percentage': round(passing_percentage, 1),
            'failing_percentage': round(failing_percentage, 1),
        },
        'most_missed': most_missed_with_percentage,
    })


# ==================== STUDENT INTERFACE ====================

def student_interface(request):
    """Student upload page"""
    questions = TeacherQuestion.objects.all()
    logger.debug(f"Student interface loaded with {questions.count()} available questions")
    
    return render(request, 'student/upload.html', {
        'questions': questions
    })

#lululul homepage
def home(request):
    """Render the homepage"""
    return render(request, 'home.html')