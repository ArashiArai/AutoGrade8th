# Multi-Submission Feature Implementation

## Overview
The autograder now supports both single and multiple question-answer submissions in one go.

## What Changed

### Backend (`autograder/views.py`)
1. **New helper function**: `process_single_submission(question_id, image_file, user)`
   - Handles individual question grading
   - Returns result dict or raises exception
   - Shared by both single and multi-submission flows

2. **Updated `grade_answer()` endpoint**:
   - Accepts arrays: `question_ids[]` and `images[]`
   - Processes submissions sequentially (reliable, simple)
   - Supports partial success (some can pass even if others fail)
   - Backward compatible with single submissions
   - Returns detailed results with success/error breakdown

### Frontend

#### New Multi-Submission Interface (`autograder/templates/student/upload_multi.html`)
- **Dynamic form**: Add/remove question-answer pairs
- **Visual feedback**: Color-coded submission cards (processing/success/error)
- **Progress tracking**: Real-time progress bar during submission
- **Detailed results**: Each submission gets its own result card with:
  - Grade breakdown (keyword + semantic scores)
  - Matched/missing keywords
  - Extracted text
  - OCR warnings if applicable
- **Error handling**: Failed submissions shown separately with error messages

#### Updated Single Submission Interface (`autograder/templates/student/upload.html`)
- Added navigation link to multi-submission mode

### URLs (`autograder/urls.py`)
- Single submission: `/api/` (unchanged)
- Multi submission: `/api/multi/` (new)
- Grading endpoint: `/api/grade/` (handles both)

## How to Use

### Single Submission (existing workflow)
1. Go to `/api/`
2. Select one question
3. Upload one image
4. Submit and see result

### Multi-Submission (new workflow)
1. Go to `/api/multi/`
2. Select first question and upload image
3. Click "Add Another Question" to add more pairs
4. Remove pairs with the X button if needed
5. Click "Submit All Answers"
6. Watch progress bar as each is processed
7. See all results at once

## Implementation Details

### Sequential Processing
- Submissions processed one at a time (not parallel)
- **Pros**: Simple, reliable, no race conditions
- **Cons**: Takes longer for many submissions
- **Future**: Could add parallel processing with threading

### Partial Success
- If 3 of 5 submissions succeed, you get:
  - 3 successful results with grades
  - 2 error cards explaining what went wrong
- Nothing is rolled back - successful grades are saved

### Backward Compatibility
- Single submission API format unchanged
- Existing single-submission form still works
- Multi-submission is opt-in via new route

## API Response Format

### Single Submission
```json
{
  "success": true,
  "grade": 85.5,
  "question_id": "Q1",
  "keyword_score": 80.0,
  "semantic_score": 90.0,
  ...
}
```

### Multi Submission
```json
{
  "success": true,
  "total": 3,
  "successful": 2,
  "failed": 1,
  "results": [
    { "index": 1, "grade": 85.5, "question_id": "Q1", ... },
    { "index": 2, "grade": 92.0, "question_id": "Q2", ... }
  ],
  "errors": [
    { "index": 3, "question_id": "Q3", "error": "Question not found" }
  ]
}
```

## Future Enhancements

### Potential improvements:
1. **Parallel processing**: Use threading/async for faster processing
2. **Resume capability**: Save progress and allow resume if interrupted
3. **Batch analytics**: Show aggregate stats across all submissions
4. **Export results**: Download all results as PDF/CSV
5. **Question duplication**: Quick-duplicate previous submission pair
6. **Drag-and-drop reordering**: Reorder submission pairs

## Testing

### Test single submission:
1. Visit `/api/`
2. Submit one question-answer pair
3. Verify result displays correctly

### Test multi-submission:
1. Visit `/api/multi/`
2. Add 3 question-answer pairs
3. Submit and verify all process correctly
4. Try with one invalid question to test partial success

### Test error handling:
1. Submit with missing question ID
2. Submit with duplicate questions
3. Submit with invalid image format
4. Verify error messages are clear

## Difficulty Assessment
- **Overall**: 5-6/10 (Medium)
- **Backend**: 4/10 (straightforward array handling)
- **Frontend**: 6/10 (dynamic form management, progress tracking)
- **Integration**: 5/10 (maintaining backward compatibility)
</contents>