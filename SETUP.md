# SEO Brain — Setup Guide

## Prerequisites
- Python 3.11+
- Screaming Frog SEO Spider (for crawl module)
- API access to: Google Search Console, GA4, Semrush, Asana, Trustpilot

---

## 1. Install dependencies

```bash
cd "SEO Brain"
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

---

## 2. Configure credentials

```bash
cp .env.example .env
```

Edit `.env` and fill in:

| Variable | Where to get it |
|---|---|
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | [Google Cloud Console](https://console.cloud.google.com) → OAuth 2.0 credentials |
| `GSC_SITE_URL` | Your verified property URL in GSC (with trailing slash) |
| `GA4_PROPERTY_ID` | GA4 → Admin → Property Settings → Property ID |
| `SEMRUSH_API_KEY` | Semrush → Account → API |
| `ASANA_PAT` | Asana → My Profile → Apps → Personal Access Tokens |
| `ASANA_PROJECT_ID` | Your SEO project URL: `...asana.com/0/{PROJECT_ID}/...` |
| `ANTHROPIC_API_KEY` | [console.anthropic.com](https://console.anthropic.com) |
| `TRUSTPILOT_API_KEY` | Trustpilot Business → Integrations → API |

---

## 3. Authenticate with Google

```bash
python -m core.auth_setup
```

This opens a browser, you approve access, and your refresh token is printed.
Add it to `.env` as `GOOGLE_REFRESH_TOKEN`.

**Required Google OAuth scopes:**
- `https://www.googleapis.com/auth/webmasters.readonly` (GSC)
- `https://www.googleapis.com/auth/analytics.readonly` (GA4)
- `https://www.googleapis.com/auth/business.manage` (GBP + Reviews)

---

## 4. Initialise the database

```bash
python main.py init
```

---

## 5. Import your existing reviews (if you have a CSV export)

```bash
# Google reviews CSV: columns rating, body, author, date
python main.py import-reviews google_reviews.csv --source-name google

# Trustpilot CSV
python main.py import-reviews trustpilot_reviews.csv --source-name trustpilot
```

Or pull live via API:
```bash
python main.py pull reviews
```

---

## 6. First full data pull

```bash
python main.py pull
```

This pulls GSC (90 days), GA4 (90 days), Semrush keywords + competitor gaps.
Takes ~5-10 minutes depending on data volume.

---

## 7. Run the first agent

```bash
python main.py agent
```

This scores all opportunities, detects anomalies, mines reviews, creates
Asana tasks, and generates your first weekly report.
Takes ~15-25 minutes on first run (shorter after that).

---

## 8. Launch the dashboard

```bash
python main.py dashboard
```

Opens at [http://localhost:8501](http://localhost:8501)

---

## 9. Start the scheduler (optional — for full automation)

```bash
python main.py schedule
```

Runs as a background process:
- **Daily 06:00** — pulls GSC, GA4
- **Monday 07:00** — full autonomous agent run

For production, run with `nohup` or as a systemd service:
```bash
nohup python main.py schedule > logs/scheduler.log 2>&1 &
```

---

## CLI Reference

```bash
python main.py init                      # Initialise DB
python main.py pull                      # Pull all sources
python main.py pull gsc                  # Pull single source
python main.py score                     # Score opportunities
python main.py agent                     # Full autonomous run
python main.py agent --no-pull           # Agent, skip data pull
python main.py reviews                   # Mine reviews
python main.py import-reviews FILE.csv   # Import CSV reviews
python main.py import-crawl ./sf_export  # Import Screaming Frog export
python main.py alerts                    # Show active alerts
python main.py ask "Your question here"  # AI Copilot
python main.py dashboard                 # Launch dashboard
python main.py schedule                  # Start scheduler
```

---

## Screaming Frog integration

Two modes:

**Auto crawl** (requires Screaming Frog CLI license):
```bash
python main.py crawl
```

**Import existing export** (free):
1. In Screaming Frog: Bulk Export → Internal → All
2. Save CSVs to a folder
3. Run: `python main.py import-crawl /path/to/export/folder`

---

## Project structure

```
SEO Brain/
├── main.py                    # CLI entry point
├── config.yaml                # Brand config, targets, weights
├── .env                       # API credentials (never commit)
├── requirements.txt
├── core/
│   ├── config.py              # Unified config loader
│   ├── database.py            # SQLite schema + helpers
│   └── auth_setup.py          # Google OAuth helper
├── connectors/
│   ├── gsc.py                 # Google Search Console
│   ├── ga4.py                 # Google Analytics 4
│   ├── semrush.py             # Semrush API
│   ├── asana_client.py        # Asana task management
│   ├── screaming_frog.py      # SF CLI + CSV import
│   ├── gbp.py                 # Google Business Profile
│   └── reviews.py             # Google + Trustpilot reviews
├── intelligence/
│   ├── opportunity_scorer.py  # Revenue-weighted scoring engine
│   ├── review_miner.py        # Claude-powered review analysis
│   ├── anomaly_detector.py    # Pre-drop signals + traffic drops
│   ├── seasonal_forecaster.py # Seasonal demand prediction
│   ├── content_gap_analyzer.py # Topic cluster gap analysis
│   ├── competitor_tracker.py  # Competitor new page monitoring
│   └── location_intelligence.py # Location page scoring + briefs
├── agents/
│   ├── autonomous_agent.py    # Weekly autonomous run orchestrator
│   └── copilot.py             # Natural language AI interface
├── dashboard/
│   └── app.py                 # Streamlit dashboard
├── reports/
│   └── weekly_report.py       # HTML email report generator
└── data/
    ├── seo_brain.db           # SQLite database (gitignored)
    └── raw/                   # Screaming Frog exports (gitignored)
```
