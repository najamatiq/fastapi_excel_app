import io
import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import JSONResponse

app = FastAPI(
    title="FastAPI Excel / Blackboard DDA App",
    description=(
        "Provides endpoints for general Excel data access as well as "
        "Blackboard Digital Data Access (DDA) workflows such as roster "
        "uploads, grade exports, and course analytics."
    ),
    version="1.0.0",
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

SUPPORTED_EXTENSIONS = {".csv", ".xlsx", ".xls"}


def _read_upload(file: UploadFile) -> pd.DataFrame:
    """Read an uploaded CSV or Excel file into a DataFrame."""
    filename = file.filename or ""
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail=(
                f"Unsupported file type '{ext}'. "
                f"Accepted formats: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
            ),
        )
    contents = file.file.read()
    try:
        if ext == ".csv":
            return pd.read_csv(io.BytesIO(contents))
        return pd.read_excel(io.BytesIO(contents))
    except Exception as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Could not parse file: {exc}",
        ) from exc


# ---------------------------------------------------------------------------
# Existing endpoint
# ---------------------------------------------------------------------------

# Load Excel file
df = pd.read_excel("students.xlsx")


@app.get("/students", summary="List all students from the default spreadsheet")
def get_students():
    """Return every row in the pre-loaded students.xlsx workbook."""
    return JSONResponse(content=df.to_dict(orient="records"))


# ---------------------------------------------------------------------------
# Blackboard DDA – Roster Upload
# ---------------------------------------------------------------------------

REQUIRED_ROSTER_COLUMNS = {"student_id", "first_name", "last_name", "email", "course_id"}


def _df_to_records(df: pd.DataFrame) -> list:
    """Convert a DataFrame to JSON-serialisable records (NaN → null)."""
    return df.astype(object).where(pd.notna(df), None).to_dict(orient="records")


@app.post(
    "/dda/roster/upload",
    summary="Upload a course roster (CSV or XLSX)",
    tags=["DDA – Roster"],
)
async def upload_roster(file: UploadFile = File(...)):
    """
    **Blackboard DDA – Roster Upload**

    Upload a CSV or Excel roster file exported from Blackboard.

    **Expected columns** (case-insensitive):
    `student_id`, `first_name`, `last_name`, `email`, `course_id`

    **Returns** a summary including total rows, any rows with missing
    required fields, and a preview of the first five records.

    Common error responses:
    - **415** – unsupported file format
    - **422** – file could not be parsed or required columns are missing
    """
    roster_df = _read_upload(file)
    roster_df.columns = [c.strip().lower().replace(" ", "_") for c in roster_df.columns]

    missing_cols = REQUIRED_ROSTER_COLUMNS - set(roster_df.columns)
    if missing_cols:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Roster is missing required column(s): {sorted(missing_cols)}. "
                "Please export the file from Blackboard with all required fields."
            ),
        )

    incomplete_rows = roster_df[
        roster_df[list(REQUIRED_ROSTER_COLUMNS)].isnull().any(axis=1)
    ]

    return JSONResponse(
        content={
            "status": "success",
            "total_rows": len(roster_df),
            "incomplete_rows": len(incomplete_rows),
            "incomplete_row_indices": incomplete_rows.index.tolist(),
            "preview": _df_to_records(roster_df.head(5)),
        }
    )


# ---------------------------------------------------------------------------
# Blackboard DDA – Grade Export
# ---------------------------------------------------------------------------

REQUIRED_GRADE_COLUMNS = {"student_id", "course_id", "grade"}


@app.post(
    "/dda/grades/export",
    summary="Process a grade export file (CSV or XLSX)",
    tags=["DDA – Grades"],
)
async def process_grade_export(file: UploadFile = File(...)):
    """
    **Blackboard DDA – Grade Export**

    Upload a grade-export CSV or Excel file from Blackboard Grade Center.

    **Expected columns** (case-insensitive):
    `student_id`, `course_id`, `grade`

    **Returns** per-course grade statistics (mean, min, max, count) and a
    preview of the first five records.

    Common error responses:
    - **415** – unsupported file format
    - **422** – file could not be parsed or required columns are missing
    """
    grades_df = _read_upload(file)
    grades_df.columns = [c.strip().lower().replace(" ", "_") for c in grades_df.columns]

    missing_cols = REQUIRED_GRADE_COLUMNS - set(grades_df.columns)
    if missing_cols:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Grade file is missing required column(s): {sorted(missing_cols)}. "
                "Export from Blackboard Grade Center with all required fields."
            ),
        )

    grades_df["grade"] = pd.to_numeric(grades_df["grade"], errors="coerce")
    stats = (
        grades_df.groupby("course_id")["grade"]
        .agg(count="count", mean="mean", min="min", max="max")
        .round(2)
        .reset_index()
        .to_dict(orient="records")
    )

    return JSONResponse(
        content={
            "status": "success",
            "total_rows": len(grades_df),
            "course_statistics": stats,
            "preview": _df_to_records(grades_df.head(5)),
        }
    )


# ---------------------------------------------------------------------------
# Blackboard DDA – Course Analytics
# ---------------------------------------------------------------------------

REQUIRED_ANALYTICS_COLUMNS = {"course_id", "student_id", "activity_type", "timestamp"}


@app.post(
    "/dda/course-analytics",
    summary="Process a course activity / analytics file (CSV or XLSX)",
    tags=["DDA – Analytics"],
)
async def process_course_analytics(file: UploadFile = File(...)):
    """
    **Blackboard DDA – Course Analytics**

    Upload a course-activity report (CSV or XLSX) downloaded from
    Blackboard's course analytics or DDA data feed.

    **Expected columns** (case-insensitive):
    `course_id`, `student_id`, `activity_type`, `timestamp`

    **Returns** activity counts per course and per activity type, plus a
    preview of the first five records.

    Common error responses:
    - **415** – unsupported file format
    - **422** – file could not be parsed or required columns are missing
    """
    analytics_df = _read_upload(file)
    analytics_df.columns = [
        c.strip().lower().replace(" ", "_") for c in analytics_df.columns
    ]

    missing_cols = REQUIRED_ANALYTICS_COLUMNS - set(analytics_df.columns)
    if missing_cols:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Analytics file is missing required column(s): {sorted(missing_cols)}. "
                "Download the activity report from Blackboard with all required fields."
            ),
        )

    activity_by_course = (
        analytics_df.groupby("course_id")["student_id"]
        .count()
        .rename("total_events")
        .reset_index()
        .to_dict(orient="records")
    )
    activity_by_type = (
        analytics_df.groupby("activity_type")["student_id"]
        .count()
        .rename("count")
        .reset_index()
        .to_dict(orient="records")
    )

    return JSONResponse(
        content={
            "status": "success",
            "total_rows": len(analytics_df),
            "activity_by_course": activity_by_course,
            "activity_by_type": activity_by_type,
            "preview": _df_to_records(analytics_df.head(5)),
        }
    )
