# EngageIQ

A local Flask application for historical Facebook engagement analytics, pre-publication prediction and engagement clustering. The interface uses a quiet light palette, teal emphasis, persistent sidebar navigation, sample-size context and separate analytics and prediction workflows.

## Documents

- [Technical guide and walkthrough](output/pdf/EngageIQ_Technical_Guide_and_Walkthrough.pdf): how the code runs, diagrams, the caption benchmark, and every screen with close-ups.
- [Setup and project guide](output/pdf/EngageIQ_Setup_and_Project_Guide.pdf): short setup reference.
- [Project report](output/report/): the academic report as DOCX and PDF.

## Project layout

| Path | Contents |
| --- | --- |
| `app.py`, `run.ps1`, `START_ENGAGEIQ.cmd` | Flask entry point and Windows launcher |
| `backend/`, `templates/`, `static/` | API, planner, page shell, scripts and styles |
| `ml/`, `models/` | Training and caption evaluation, saved models and metrics |
| `data/` | Raw UCI files and prepared CSVs |
| `scripts/` | Download, prepare, train, preflight, serve, benchmark and package |
| `tests/` | Automated tests |
| `docs/` | API, dataset, model and plan documents; `docs/guide/` builds the technical guide |
| `output/` | Finished PDFs, report and benchmark results |

## Run on Windows

For automatic setup, dependency checks, data/model recovery and browser launch:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\run.ps1
```

Or double-click `START_ENGAGEIQ.cmd`. No administrator privileges or permanent policy changes are required. The launcher finds/installs Python 3.13 via winget, uses a local virtual environment, verifies all pinned packages, checks real data and models, then selects a free port from 5055 to 5065. It opens the browser when ready. Keep the terminal open; Ctrl+C stops the site. Use `-SetupOnly` to only install/check, or `-NoBrowser` to suppress opening a browser. Internet is needed for first-time dependency installation or missing raw data. The short setup guide is `output/pdf/EngageIQ_Setup_and_Project_Guide.pdf`.

Manual setup is also supported:

Python 3.13 was used for this build. From this folder in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-lock.txt
.\.venv\Scripts\python app.py
```

Open http://127.0.0.1:5055. The CSV datasets, trained model artifacts and Chart.js library are bundled, so normal use needs no internet. Stop the server with Ctrl+C. No cloud deployment is configured. This is a local research workspace, not a multi-user hosted service.


## Draft planner

Open **Draft planner** from the sidebar. Paste a draft, configure scenarios A and B, and choose the historical dataset and optional dates. **Compare scenarios** shows matched post counts, medians, the middle half of observations, separate experimental predictions, and editorial feedback. **Save plan** records the draft, filter settings, estimates, evidence, and feedback in the current browser's SQLite history.

Historical cohorts use the same matching level for both scenarios. The planner tries format, weekday and a six-hour window first, then format and weekday, then format only. Date and dataset filters apply throughout. Cohorts with fewer than 20 posts show their sample counts with the median and spread withheld.

The default local draft review uses built-in editorial rules and works offline. To enable AI feedback, set `OPENAI_API_KEY` and `ENGAGEIQ_AI_MODEL` in the environment that launches EngageIQ and restart it. Choose a Responses API model that supports Structured Outputs. Select the AI checkbox when you want to send the draft and aggregate evidence to OpenAI. The editor chooses from a predefined set of suggestions and can point to exact draft excerpts. EngageIQ calculates all displayed statistics locally. If the request fails, the planner shows the local review and still lets you save.

### Evaluate caption-aware prediction

Run this offline experiment with a newer authorized CSV that has captions and posts from multiple pages:

```powershell
.\.venv\Scripts\python -m ml.evaluate_captions data/new_posts.csv --cutoff 2026-01-01 --holdout-page page_c --output caption_evaluation.json
```

Use the columns `post_id,page_id,published_at,post_type,caption,page_likes,paid,total_interactions`. Use an ISO 8601 publication timestamp with a timezone, the page likes and paid status known before publishing, and the final interaction count measured after the same observation window for every post. Supported formats are photo, video, link, status and reel. Use at least two training pages and one held-out page. You may pass `--holdout-page` more than once.

Choose the date and holdout pages before looking at results. The evaluator compares a median baseline, a metadata-only Ridge model and the same Ridge model with caption TF-IDF. It reports MAE and sample sizes overall and by format for later posts from seen pages and later posts from held-out pages. Predictors and text preprocessing fit on earlier posts from training pages. The bundled historical files lack captions and the prediction dataset covers one brand, so assessing real caption lift requires the newer CSV.

### Results on real multi-page data

Caption features beat the metadata-only Ridge in all four test cohorts, but the simple training median had the lowest error in all four. The live app therefore keeps its bundled model. Values are mean absolute error; lower is better.

| Source and cohort | Posts / pages | Median | Metadata Ridge | Caption Ridge |
| --- | --- | --- | --- | --- |
| TopPosts 2022, seen pages | 273 / 26 | 174.59 | 246.59 | 220.76 |
| TopPosts 2022, held-out pages | 106 / 10 | 175.67 | 268.08 | 258.79 |
| Bright Data 2023-2024, seen pages | 344 / 1 | 7,314.63 | 7,717.94 | 7,589.85 |
| Bright Data 2023-2024, held-out pages | 9 / 9 | 3,381.56 | 5,035.84 | 4,295.47 |

Full scores and source hashes are in `output/pdf/EngageIQ_Caption_Benchmark.json`. The raw source files are not redistributed here; the guide links to them. To rerun, install `openpyxl==3.1.5` and use `python -m scripts.run_caption_benchmark --help`.

## Rebuild the technical guide

```powershell
.\.venv\Scripts\python -m pip install reportlab pillow
.\.venv\Scripts\python docs/guide/build_guide.py
```

This needs the Windows Segoe UI and Consolas fonts. Diagram sources are in `docs/guide/diagrams.json`, and the screen captures are in `docs/guide/assets/`.

## Reproduce the data and models

```powershell
.\.venv\Scripts\python scripts/download_datasets.py
.\.venv\Scripts\python scripts/prepare_datasets.py
.\.venv\Scripts\python scripts/train_models.py
.\.venv\Scripts\python -m pytest -q
```

Download requires internet. The downloader preserves TLS verification and uses Windows curl with the OS trust store if Python's trust store fails. Exact raw source URLs and SHA-256 checksums are in `data/raw/sources.json`. Keep the pinned dependencies when loading the bundled trusted Joblib models. Restart Flask after retraining.

## Implemented stages

1. Flask architecture, dependencies, JSON errors and local SQLite.
2. Real UCI dataset download and cleaning, with row-level quality counts.
3. Descriptive analytics: reactions, comments, shares, mean, median, formats and time.
4. Leakage-safe preprocessing and expanding-month model validation.
5. Nine model/target candidates including a median baseline; saved evaluation artifact.
6. Log-scaled K-Means, selecting k from 2–5 by sampled silhouette.
7–8. Analytics, prediction, upload, export and history APIs with SQLite persistence.
9–10. Responsive interface, local interactive charts, filters and scenario comparison.
11. Automated functional/integrity tests and documentation; desktop and narrow viewport review.

## Important interpretation

Analytics: reactions + comments + shares. Likes are already included in reactions and are not added again. No reach-based engagement rate is shown. Analytics and prediction datasets are never pooled. Recorded historical timestamps have no confirmed timezone.

Prediction: Facebook Metrics from 2014, a single cosmetics brand, 500 posts. Train months 1–9 (345 posts), test months 10–12 (155 posts). Ridge with log target was selected on validation MAE. Test MAE **135.86**, RMSE **252.03**, R² **−0.011**; median baseline MAE **136.71**. The gain is very small and predictive utility is limited. Predictions are demonstrations, not contemporary marketing recommendations. The saved model retains the untouched-test evaluation setup and is not refitted on all 500 rows.

CSV upload supports `post_type, post_date, comments, shares, reactions` or `likes`, plus optional `post_id`; native UCI names work too. It reports rejected/duplicate rows, keeps real viral outliers and enables descriptive analysis without retraining. Uploaded files and history stay under `instance/`, outside public assets. This browser's signed session cookie selects its history and upload. Data survives a server restart while the cookie and instance files remain available. Clearing cookies loses access to that browser's records.

See [API documentation](docs/API_DOCUMENTATION.md), [model report](docs/MODEL_REPORT.md), [dataset sources](docs/DATASET_SOURCES.md), and the supplied [implementation plan](docs/IMPLEMENTATION_PLAN.md).
