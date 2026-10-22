# Job Vacancy Management & CV Screening

A [Streamlit](https://streamlit.io) web app that helps an HR team manage job vacancies and do a
first screening of applicants' CVs. HR creates a vacancy, uploads up to ten PDF CVs, and the app
extracts the text, scores each CV against the vacancy's required skills with transparent
**rule-based scoring**, and groups candidates into *Direkomendasikan*, *Masih Di review* or
*Ditolak*.

Built as the final project of a Machine Learning Developer internship.

**Live demo:** [ISI: Streamlit app URL]

![Dashboard](docs/dashboard.png)

## Features

- **Vacancy dashboard.** Cards with location, employment type and the number of analysed
  applicants; *Show Details* opens responsibilities, requirements and required skills.
- **Deactivate or delete.** From *Show Details*, a vacancy can be deactivated (still listed, but
  it accepts no new CVs) and reactivated, or deleted after a confirmation; deleting also removes
  its uploaded CVs and analysis results.
- **Create New Vacancy.** Describe the role in free text and let an LLM draft the title,
  responsibilities, requirements and skills (optional), then edit everything in tables and save.
- **Company Profile.** Company name, narrative and weighted company values (weights must total
  100%); an LLM can propose the values from the narrative (optional). The profile is stored as
  reference data for HR; it is not used in CV scoring.
- **Upload CV & analysis.** Up to 10 PDFs per run. For each CV the app extracts the text, scores
  it, stores the file and the result, and shows a results table that can be downloaded as JSON.

![CV analysis](docs/cv-analysis.png)

## How the scoring works

Each skill in the vacancy's `skills_required` is one rule: *does the skill appear in the CV?*

1. **Extract.** Text is read from every page of the PDF with `pdfplumber`, then lower-cased and
   whitespace-normalised.
2. **Match.** A skill matches as a whole word or phrase, case-insensitively. Spaces, hyphens,
   slashes and underscores between its words are interchangeable, so "Design Thinking" also
   matches "design-thinking". `SQL` does not match inside `MySQL`.
3. **Score.** `skill_score = matched / required × 100`, rounded to one decimal.
   `total_score` currently equals `skill_score`; it is a separate field so further rules can
   be weighted in later without changing the result format.
4. **Categorise.**

   | Total score | Category |
   |---|---|
   | ≥ 70 | Direkomendasikan |
   | 40 – 69.9 | Masih Di review |
   | < 40 | Ditolak |

The thresholds and the file limit are set in `recruitment/config.py`. Every result lists the
matched and missing skills, so HR can see exactly why a candidate got their score.

## Project structure

```
.
├── app.py                       # Entry point: page setup and navigation
├── views/                       # One file per page (layout and interaction only)
│   ├── dashboard.py
│   ├── create_vacancy.py
│   ├── company_profile.py
│   └── upload_cv.py
├── recruitment/                 # Application logic, independent of the pages
│   ├── config.py                # Paths, thresholds, AI defaults
│   ├── vacancies.py             # Vacancy schema, validation, storage
│   ├── cv_parser.py             # PDF -> text
│   ├── scoring.py               # Rule-based scoring and categories
│   ├── analysis.py              # CV pipeline, uploaded files, results storage
│   ├── company.py               # Company profile and value weights
│   ├── ai.py                    # Optional OpenRouter client (free models only)
│   ├── storage.py               # JSON helpers
│   └── ui.py                    # Theme, headers, navigation helpers
├── data/
│   ├── vacancies/               # <job_id>.json, one file per vacancy
│   ├── company_profile.json
│   ├── analysis_results/        # <job_id>.json, created by the app (git-ignored)
│   └── uploads/<job_id>/        # uploaded CVs, created by the app (git-ignored)
├── tests/                       # pytest: unit tests and end-to-end tests with AppTest
└── docs/                        # Screenshots (fictional sample data)
```

Data is stored as JSON files, one per vacancy and one results file per vacancy. A vacancy needs
`job_id`, `title`, `created_at` and, to be scored, a non-empty `skills_required` list.

## Run locally

Requires Python 3.11 or newer.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
streamlit run app.py
```

## AI assistant (optional)

The app works fully without AI; the draft buttons then ask you to fill the tables manually. To
enable it, create an API key at [openrouter.ai/keys](https://openrouter.ai/keys) and set it in
one of these places. Never commit a key.

- **Local:** copy `.env.example` to `.env` (git-ignored) and fill in `OPENROUTER_API_KEY`.
- **Streamlit Community Cloud:** *Manage app → Settings → Secrets*, using the format in
  `.streamlit/secrets.toml.example`.

```toml
[openrouter]
api_key = "sk-or-..."
model = "openai/gpt-oss-20b:free"
```

Only free models are accepted: IDs ending in `:free`, or `openrouter/free`, which routes to any
currently available free model. The app refuses other models, so a paid model cannot be used by
accident. Free models are rate-limited by OpenRouter; when a limit is hit, the page says so and
the form stays usable.

## Tests

```bash
pytest
ruff check .
ruff format --check .
```

The suite covers the scoring rules, PDF extraction (with generated PDFs), the vacancy, results
and company stores, the AI client with every error path (no network), and the real pages end to
end with Streamlit's `AppTest`.

## Limitations

- Matching is keyword-based. Synonyms and spelling variants ("Premiere Pro" vs "Premier Pro")
  are not normalised, and a skill that is mentioned counts as matched regardless of context.
- Scanned CVs (images without a text layer) cannot be read; they are skipped with a message.
  There is no OCR.
- Only `skills_required` is scored; education and years of experience are shown but not scored.
- On Streamlit Community Cloud the file system is temporary: uploaded CVs, results and newly
  created vacancies are lost when the app restarts. A database would be needed for real use.
- There is no login, so anyone with the link can see uploaded CVs. CVs are personal data: do
  not use the public demo with real applicants' CVs.

## Tech stack

Python, Streamlit, pandas, pdfplumber, requests, python-dotenv, OpenRouter API, pytest, ruff.