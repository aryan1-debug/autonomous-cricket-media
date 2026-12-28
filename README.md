# Cricket Media Research Engine

CPU-only research tooling for RSS metadata, historical Cricsheet match data, and manually exported Google Trends data. It stores source links and results in SQLite, creates a daily report of up to 20 evidence-backed opportunities, and includes a small original-visual MP4 rendering demo.

The demo is not a production video workflow: it has no narration, live match data, LLM script generation, or YouTube publishing. The GitHub Actions workflow runs research only. If there is not enough source data, the research report says so instead of inventing stories or statistics.

## What it uses

- Python standard library for RSS/XML, HTTP, JSON, ZIP, CSV, and SQLite.
- Pillow and the bundled imageio-ffmpeg binary for local graphics and MP4 rendering; `cryptography` is an optional dependency for encrypted cloud state.
- `pytest` only for tests; FastAPI and its existing dependencies remain for the existing backend.
- No GPU, paid API, NLP model, pandas, Redis, or Celery is used by the research engine.
- Historical innings summaries are marked as historical and scoped to the imported archive. They are never presented as live scores or as all-time records without verified archive coverage.
- Google Trends’ public API is currently a limited alpha. This project marks that integration unsupported; it imports a manual Trends CSV instead and does not scrape the Trends website.
- RSS feeds are disabled by default. Configure only feeds whose terms you reviewed and that explicitly permit the intended business use. BBC RSS is not a default source: its terms say business use of its metadata/feed requires permission and may involve a fee.

## Windows setup (PowerShell)

Run from the workspace root:

```powershell
Set-Location 'D:\python\app js'
if (-not (Test-Path '.\.venv\Scripts\python.exe')) {
    py -3.12 -m venv .venv
}
& '.\.venv\Scripts\python.exe' -m pip install -e '.\backend[cloud,test]'
& '.\.venv\Scripts\python.exe' -m pytest '.\backend\tests' -q
Set-Location '.\backend'
if (-not (Test-Path '.\.env')) {
    Copy-Item '.\.env.example' '.\.env'
}
```

From the backend directory, edit `.\.env` only after confirming a feed’s terms. Leave `CRICKET_RSS_FEEDS_JSON=[]` to disable network collection. Example shape (replace both example URLs with a reviewed source and its terms page):

```text
CRICKET_RSS_FEEDS_JSON=[{"name":"Reviewed cricket feed","url":"https://feed.example.test/cricket.xml","terms_url":"https://feed.example.test/terms","commercial_use_allowed":true,"min_interval_seconds":3600}]
```

`commercial_use_allowed` is an explicit operator assertion, not an automatic legal review. Feeds are polled no more often than every 15 minutes and their published RSS TTL is honored. Network collection is sequential and has response-size/time limits. Temporary network failures and HTTP 5xx responses are retried up to three attempts with short backoff; HTTP 429 is not retried and its `Retry-After` delay is honored.

## Commands

Run from `D:\python\app js\backend` with the workspace virtual environment:

```powershell
& '..\.venv\Scripts\python.exe' -m cricket_media.research.cli run
& '..\.venv\Scripts\python.exe' -m cricket_media.research.cli report --date 2026-12-28
```

The default SQLite file is `backend\data\research.sqlite3`; reports are written under `backend\reports`. `run` collects configured feeds and then reports only stored evidence. With no approved feeds and no imported data, it writes an explicit empty report.

### Original-visual video demo

From `D:\python\app js\backend`, render a short silent MP4:

```powershell
& '..\.venv\Scripts\python.exe' -m cricket_media.video.demo
```

The output is `backend\output\cricket-research-demo.mp4`. The video uses
original graphics and generic Hinglish copy; it contains no match footage,
statistics, news claims, or audio. A local Hindi text-to-speech voice is not
available on the inspected machine, so no online TTS provider is silently used.

### Create a review-ready cricket Short

After running research and ensuring at least one source-backed opportunity exists:

```powershell
& '..\\.venv\\Scripts\\python.exe' -m cricket_media.research.cli make-short --date 2026-12-28 --index 1 --output-dir output/short
```

This creates a Hinglish script, SRT subtitle file, source list, 9:16 MP4, and 16:9 thumbnail. It uses original graphics and local eSpeak/eSpeak NG narration; install an offline speech engine and a suitable voice on the machine first. The default voice is `en-in`; change it with `--voice` to a voice installed on your system. Voice quality and Hindi pronunciation depend on the installed voice. No online paid TTS is called.

The video package is a draft. RSS metadata is not fact-checking: verify every factual statement and confirm visual/source rights before publishing. The workflow does not upload to YouTube.

### Historical Cricsheet data

Download a JSON ZIP from the official [Cricsheet downloads page](https://cricsheet.org/downloads/) yourself, review its current terms and attribution requirements, then ingest it:

```powershell
& '..\.venv\Scripts\python.exe' -m cricket_media.research.cli ingest-cricsheet --archive 'D:\data\cricsheet-json.zip' --confirm-terms
```

The importer reads JSON entries from the ZIP without extracting the archive, processes one match at a time, and stores historical innings totals, wickets, legal balls, teams, players, match date, and dataset version. `--confirm-terms` is required; the importer does not download data or bypass the source site.

### Google Trends CSV

Export one query at a time from the Google Trends UI and import the CSV:

```powershell
& '..\.venv\Scripts\python.exe' -m cricket_media.research.cli import-trends --csv 'D:\data\trends.csv' --query 'India cricket' --geography IN
```

Imported interest values are relative Google Trends indices (0–100), not search-volume counts. Each observation is labeled `manual_csv_export`; no official API call is made.

## GitHub Actions research schedule

`.github/workflows/cricket-daily.yml` runs the tests and research engine daily at 03:07 Asia/Kolkata, with a manual `workflow_dispatch` option. GitHub-hosted runners are temporary, so the workflow encrypts SQLite state with Fernet and retains the encrypted artifact for seven days. The database is capped at 30 MiB; with encryption overhead, seven daily artifacts use about 300 MB, leaving room within the 500 MB GitHub Free storage allowance. Manual reruns also create artifacts. If the database limit is exceeded, the workflow fails rather than silently dropping history.

Before the first run, configure the repository Actions secret `CRICKET_RESEARCH_STATE_KEY` with a Fernet key. Configure `CRICKET_RSS_FEEDS_JSON` as a repository Actions variable only after reviewing each feed's terms. Feed collection is disabled by default. The artifact is encrypted and not readable from the public repository without the secret. Never commit the key or put it in workflow logs.

GitHub's scheduled runs are best-effort and can be delayed or dropped; scheduled workflows in public repositories are disabled after 60 days without repository activity. GitHub's native failed-run notifications follow the account's notification settings. The hosted runner's SQLite state is persisted, but the Markdown report itself is currently temporary to the run.

## Research output

The report includes up to 20 opportunities with category, extracted teams/players, preserved source URLs, publication timestamp (or an explicit “not provided”), evidence type, score components, and a note that RSS ideas are leads—not fact checks. Categories are news, statistics, history, records, IPL, international cricket, women’s cricket, controversies, and business.

News/trend scores use fixed weights: recency 25, cross-source corroboration 20, observed Trends interest 25, India relevance 15, and novelty 15. Missing signals contribute zero and lower `signal_coverage`; scores are not silently rescaled. Historical archive-opportunity scores are separate and labeled as rankings within the imported sample, not live trend scores or verified world records.

## Scope and limitations

- No default news feeds are enabled because free commercial-use rights have not been verified for a source in this workspace.
- Cricsheet archive pages were not accessible for terms/format verification during the audit. Review the current terms yourself before confirming ingestion.
- No live scores, unsupported Trends scraping, claims of global statistical records, narrated production videos, YouTube OAuth, or public publishing are implemented. The GitHub Actions workflow runs research only and will not upload or publish.
- Windows Task Scheduler task `CricketMediaDailyResearch` is registered on this PC for 03:00 Asia/Kolkata. It runs only the research/report command; it does not create videos or publish. It can wake the laptop from sleep and start a missed run when available, but cannot run while the machine is powered off. The research report remains empty until permitted source data is configured.
- The Windows scheduled task uses the current user session. The GitHub Actions workflow runs independently of the laptop but does not replace the local task.
- Local research data, reports, and `.env` are ignored by Git. Cloud SQLite state is stored only as an encrypted Actions artifact.

See [API_COSTS.md](./API_COSTS.md) for the zero-budget source and cost policy.
