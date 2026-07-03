# PDF Report Card Feature

## Overview
Students can now download professional PDF report cards for their submissions.

## Features

### Single Submission Report
- **Student info**: Name, date, question ID
- **Question text**: The question that was answered
- **Large grade display**: Color-coded (green for pass, red for fail)
- **Score breakdown**: Keyword score, semantic score, weights, and contributions
- **Keyword analysis**: Matched and missing keywords
- **Extracted text**: OCR output from the submission

### Multi-Submission Report
- **Summary page**: Overview of all submissions with average grade
- **Summary table**: Quick view of all questions and grades
- **Detailed pages**: Each submission gets its own detailed page
- **Professional formatting**: Multi-page PDF with consistent styling

## How to Use

### Single Submission
1. Submit a question-answer pair at `/api/`
2. Wait for results to display
3. Click **"Download Report Card (PDF)"** button
4. PDF downloads automatically with filename: `report_card_Q1_20250128.pdf`

### Multi-Submission
1. Submit multiple question-answer pairs at `/api/multi/`
2. Wait for all results to display
3. Click **"Download Full Report (PDF)"** button
4. PDF downloads with all submissions included

## Technical Details

### Backend (Python)
- **Library**: ReportLab
- **PDF Generator**: `autograder/pdf_generator.py`
- **Views**: 
  - `/api/download-report/<answer_id>/` - Single submission
  - `/api/download-multi-report/` - Multiple submissions

### Frontend (JavaScript)
- Single submission: Direct link to download endpoint
- Multi-submission: POST request with JSON data, blob download

### Styling
- Professional color scheme (blue headers, green/red grades)
- Tables with alternating row colors
- Clear section headings
- Responsive layout for letter-sized paper

## API Endpoints

### Single Submission PDF
```
GET /api/download-report/<answer_id>/
```
- Requires authentication
- Student can only download their own submissions
- Returns PDF file for download

### Multi-Submission PDF
```
POST /api/download-multi-report/
Content-Type: application/json

{
  "submissions": [
    {
      "question_id": "Q1",
      "question_text": "...",
      "grade": 85.5,
      "keyword_score": 80.0,
      "semantic_score": 90.0,
      ...
    }
  ]
}
```
- Requires authentication
- Returns PDF file for download

## PDF Structure

### Single Submission PDF
1. **Header**: Title and student info
2. **Question Section**: Question text
3. **Grade Display**: Large, color-coded percentage
4. **Score Breakdown Table**: Components, scores, weights
5. **Keywords Analysis**: Matched and missing lists
6. **Extracted Text**: OCR output
7. **Footer**: Auto-generated note

### Multi-Submission PDF
1. **Cover Page**: Summary info and grades table
2. **Individual Pages**: One page per submission
3. **Consistent Formatting**: Same style throughout

## File Naming Convention
- Single: `report_card_{question_id}_{date}.pdf`
- Multi: `multi_submission_report_{timestamp}.pdf`

## Testing

### Test Single PDF:
1. Go to `/api/`
2. Submit one answer
3. Click download button
4. Verify PDF opens correctly

### Test Multi PDF:
1. Go to `/api/multi/`
2. Add 2-3 question-answer pairs
3. Submit all
4. Click download button
5. Verify all submissions appear in PDF

## Future Enhancements
- Add school/institution logo
- Include teacher feedback section
- Add charts/graphs for analytics
- Email PDF to student automatically
- Batch download for teachers (all student reports)
</contents>