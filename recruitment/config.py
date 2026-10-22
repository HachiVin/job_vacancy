"""Static configuration: storage paths, scoring thresholds, and AI defaults."""

from __future__ import annotations

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
VACANCIES_DIR = DATA_DIR / "vacancies"  # one <job_id>.json per vacancy
RESULTS_DIR = DATA_DIR / "analysis_results"  # one <job_id>.json (list of candidates) per vacancy
UPLOADS_DIR = DATA_DIR / "uploads"  # uploaded CVs, stored as uploads/<job_id>/<file>.pdf
COMPANY_PROFILE_PATH = DATA_DIR / "company_profile.json"

APP_TITLE = "Job Vacancy Dashboard"

EMPLOYMENT_TYPES = ["-", "Full Time", "Part Time", "Contract", "Magang", "Remote"]

# --- CV analysis (rule-based scoring) ------------------------------------------------
MAX_CV_FILES = 10  # PDFs per "Process CVs" run
RECOMMENDED_MIN_SCORE = 70.0  # score >= 70 -> Direkomendasikan
REVIEW_MIN_SCORE = 40.0  # 40 <= score < 70 -> Masih Di review, below -> Ditolak
CATEGORY_RECOMMENDED = "Direkomendasikan"
CATEGORY_REVIEW = "Masih Di review"
CATEGORY_REJECTED = "Ditolak"

# --- Session-state keys ----------------------------------------------------------------
STATE_JOB_ID = "selected_job_id"  # vacancy chosen on the dashboard for Upload CV
STATE_FLASH = "flash_message"  # one-off success message shown on the next page

# --- AI assistant (OpenRouter, optional) ------------------------------------------------
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = "openai/gpt-oss-20b:free"
FREE_ROUTER_MODEL = "openrouter/free"  # OpenRouter's router over currently free models
AI_TIMEOUT_SECONDS = 60
