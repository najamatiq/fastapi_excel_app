# fastapi_excel_app

A FastAPI application for reading Excel/CSV data, extended with support for
**Blackboard Digital Data Access (DDA)** workflows.

---

## Table of Contents

1. [Quick Start](#quick-start)
2. [Blackboard DDA Overview](#blackboard-dda-overview)
3. [API Endpoints](#api-endpoints)
4. [Error Handling](#error-handling)
5. [Faculty & Support Staff Guidance](#faculty--support-staff-guidance)

---

## Quick Start

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

Open the interactive API docs in your browser:
`http://127.0.0.1:8000/docs`

---

## Blackboard DDA Overview

### What is Blackboard DDA?

**Digital Data Access (DDA)** is Blackboard Learn's data-integration layer that
allows authorised administrators to export, import, and analyse institutional
data — such as course rosters, grades, and activity logs — in standard file
formats (CSV, XLSX).

### Role of the LMS Admin

As a **Blackboard LMS admin** you are responsible for:

| Responsibility | Description |
|---|---|
| **Roster management** | Uploading and validating course-enrolment files received from the Registrar or SIS. |
| **Grade management** | Exporting Grade Center data and sharing it with faculty or student-information systems. |
| **Course analytics** | Pulling activity reports and forwarding summarised statistics to department heads or accreditation bodies. |
| **Data quality** | Identifying and correcting rows with missing or malformed data before they are committed to Blackboard. |

### Common DDA Workflows

1. **SIS Roster Feed** – Export the enrolment CSV from your Student Information
   System (SIS), validate it with the `/dda/roster/upload` endpoint, fix any
   flagged rows, then import the corrected file into Blackboard.
2. **Grade Export** – At the end of a term, download the Grade Center XLSX from
   each course shell, run it through `/dda/grades/export` to obtain per-course
   statistics, and archive the results.
3. **Activity Audit** – Download the Blackboard course-activity report and
   submit it to `/dda/course-analytics` to identify engagement patterns or
   low-participation students.

### Key Terminology

| Term | Meaning |
|---|---|
| **DDA** | Digital Data Access — the Blackboard data-integration feature set. |
| **SIS** | Student Information System — upstream system that owns enrolment records. |
| **Grade Center** | Blackboard's grade-book module; grades can be exported as CSV/XLSX. |
| **Course Shell** | A course instance in Blackboard (e.g. `CIS101-S01-2024`). |
| **Roster** | A list of students enrolled in a course shell. |
| **Activity Feed** | A log of student interactions (logins, submissions, page views) within a course. |

---

## API Endpoints

All endpoints accept **multipart/form-data** file uploads.
Interactive documentation is available at `/docs`.

### `GET /students`

Returns all rows from the pre-loaded `students.xlsx` workbook.

**Example request (curl)**:
```bash
curl http://localhost:8000/students
```

---

### `POST /dda/roster/upload`

Validate and preview a course roster exported from Blackboard or your SIS.

**Required columns** (case-insensitive, spaces converted to underscores):
`student_id`, `first_name`, `last_name`, `email`, `course_id`

**Example request (curl)**:
```bash
curl -X POST http://localhost:8000/dda/roster/upload \
     -F "file=@CIS101_roster.xlsx"
```

**Example success response**:
```json
{
  "status": "success",
  "total_rows": 35,
  "incomplete_rows": 1,
  "incomplete_row_indices": [12],
  "preview": [...]
}
```

---

### `POST /dda/grades/export`

Process a Grade Center export file and compute per-course statistics.

**Required columns**: `student_id`, `course_id`, `grade`

**Example request (curl)**:
```bash
curl -X POST http://localhost:8000/dda/grades/export \
     -F "file=@grades_fall2024.csv"
```

**Example success response**:
```json
{
  "status": "success",
  "total_rows": 120,
  "course_statistics": [
    {"course_id": "CIS101", "count": 35, "mean": 82.4, "min": 55.0, "max": 98.0}
  ],
  "preview": [...]
}
```

---

### `POST /dda/course-analytics`

Process a Blackboard course-activity report.

**Required columns**: `course_id`, `student_id`, `activity_type`, `timestamp`

**Example request (curl)**:
```bash
curl -X POST http://localhost:8000/dda/course-analytics \
     -F "file=@activity_report.csv"
```

**Example success response**:
```json
{
  "status": "success",
  "total_rows": 540,
  "activity_by_course": [
    {"course_id": "CIS101", "total_events": 320}
  ],
  "activity_by_type": [
    {"activity_type": "login", "count": 180},
    {"activity_type": "submission", "count": 90}
  ],
  "preview": [...]
}
```

---

## Error Handling

The API returns standard HTTP status codes:

| Code | Meaning | Common cause |
|---|---|---|
| `200 OK` | Request succeeded. | — |
| `415 Unsupported Media Type` | Wrong file format. | File is not `.csv`, `.xlsx`, or `.xls`. |
| `422 Unprocessable Entity` | Validation failed. | File cannot be parsed, or required columns are missing. |
| `500 Internal Server Error` | Unexpected server error. | Contact your system administrator. |

### Example error response

```json
{
  "detail": "Roster is missing required column(s): ['email', 'student_id']. Please export the file from Blackboard with all required fields."
}
```

---

## Faculty & Support Staff Guidance

You do **not** need programming skills to use these endpoints.  
The interactive Swagger UI (available at `http://<server>/docs`) lets you upload
files and view results directly in your browser.

### Step-by-step: Uploading a Roster

1. Open `http://<server>/docs` in your browser.
2. Click **POST /dda/roster/upload** to expand the section.
3. Click **Try it out**.
4. Click **Choose File** and select your roster CSV or XLSX file.
5. Click **Execute**.
6. Review the response:
   - `total_rows` — number of records in the file.
   - `incomplete_rows` — records with blank required fields (fix these before importing into Blackboard).
   - `preview` — the first five rows so you can confirm the right file was uploaded.

### Step-by-step: Exporting Grades

1. In Blackboard, go to **Grade Center → Full Grade Center → Work Offline → Download**.
2. Select **Tab Delimited** or **Comma Separated**, include all columns, and download.
3. Open `http://<server>/docs` and use **POST /dda/grades/export** to upload the file.
4. The response gives per-course averages, which you can share with department leadership.

### Tips

- Column names are **case-insensitive** and spaces are treated as underscores,
  so `Student ID`, `student_id`, and `STUDENT ID` all work.
- If you see a `422` error, check the `detail` message — it lists exactly which
  columns are missing from your file.
- Always keep the original exported file as a backup before making edits.
