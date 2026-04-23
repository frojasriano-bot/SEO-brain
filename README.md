# 🧠 SEO Brain — Blue Car Rental

> An autonomous SEO operating system. Identifies, fixes, monitors, and reports on all SEO for Blue Car Rental — with minimal human input required.

---

## What is this?

SEO Brain connects every data source your team uses (GSC, GA4, Semrush, Screaming Frog, Asana, Google Business Profile, 8,000+ customer reviews) into a single intelligent system that:

- **Scores every keyword** by actual revenue potential — not just search volume
- **Detects ranking drops before they happen** — 7–14 day early warning signals
- **Mines 8,000+ reviews** with Claude AI to find content gaps and FAQ opportunities
- **Creates Asana tasks automatically** with full fix briefs, prioritised by revenue impact
- **Runs autonomously every Monday** — generates a full intelligence report requiring ~20 min human review
- **Answers SEO questions in plain English** — "Why did traffic drop last week?"

---

## Architecture

```
SEO Brain/
├── main.py                         # CLI entry point (all commands)
├── config.yaml                     # Brand settings, targets, scoring weights
│
├── connectors/                     # Data source connectors
│   ├── gsc.py                      # Google Search Console (queries, positions, CTR)
│   ├── ga4.py                      # Google Analytics 4 (sessions, conversions, revenue)
│   ├── semrush.py                  # Semrush (keywords, gaps, competitor rankings)
│   ├── asana_client.py             # Asana (task creation and sync)
│   ├── screaming_frog.py           # Screaming Frog CLI + CSV import
│   ├── gbp.py                      # Google Business Profile insights
│   └── reviews.py                  # Google Reviews + Trustpilot importer
│
├── intelligence/                   # AI-powered analysis engines
│   ├── opportunity_scorer.py       # ⭐ Revenue-weighted OppScore engine
│   ├── review_miner.py             # Claude review analysis → FAQ content
│   ├── anomaly_detector.py         # Pre-drop signals + traffic anomalies
│   ├── seasonal_forecaster.py      # Demand curves, content calendar alerts
│   ├── content_gap_analyzer.py     # Topic cluster gaps + cannibalization
│   ├── competitor_tracker.py       # Weekly competitor new page monitoring
│   ├── location_intelligence.py    # Location page scoring + content briefs
│   ├── schema_toolkit.py           # JSON-LD schema generator (all page types)
│   ├── sitemap_auditor.py          # Technical audit via sitemap (no SF needed)
│   └── meta_generator.py           # Bulk title tag + meta description generator
│
├── agents/
│   ├── autonomous_agent.py         # Weekly autonomous run orchestrator
│   └── copilot.py                  # Natural language AI interface
│
├── dashboard/
│   └── app.py                      # Streamlit dashboard (8 views)
│
├── data/
│   ├── seed_demo.py                # Demo data seeder (no credentials needed)
│   └── keyword_seeds.py            # 150+ pre-researched car rental keywords
│
├── core/
│   ├── database.py                 # SQLite schema (14 tables)
│   ├── config.py                   # Unified config loader
│   ├── auth_setup.py               # Google OAuth one-time setup
│   └── setup_wizard.py             # API connection tester
│
└── reports/
    └── weekly_report.py            # HTML email report generator
```

---

## The Opportunity Scoring Engine

Every keyword is scored 0–100 using a revenue-weighted formula:

```
OppScore = (Revenue Potential × 0.35)
         + (Ranking Gap      × 0.25)
         + (Competition Gap  × 0.20)
         + (Intent Score     × 0.15)
         − (Effort Penalty   × 0.05)
```

**Revenue Potential** = estimated monthly revenue if page reaches position 1  
(uses GA4 conversion rate × GSC impression volume × average booking value)

**Ranking Gap** = logarithmic distance from position 1  
**Competition Gap** = 1 − (Semrush keyword difficulty / 100)  
**Intent Score** = 1.0 Transactional → 0.25 Informational  
**Effort Penalty** = Semrush difficulty + content gap size

Result: a ranked queue of opportunities sorted by £/month revenue uplift, not vanity metrics.

---

## Key Features

### Predictive Drop Detection
Monitors GSC position trends, CTR velocity, and impression stability to surface **early warning signals 7–14 days before a full ranking drop** registers.

### Review Intelligence Pipeline
```
8,000 reviews (Google + Trustpilot)
  → Claude extracts: keywords, questions, pain points, topics
  → Maps to: GSC queries you're not ranking for
  → Generates: FAQ content in customers' own language
  → Produces: FAQPage schema markup ready to deploy
```

### Autonomous Weekly Agent
Every Monday at 07:00 the agent:
1. Pulls fresh GSC, GA4, Semrush data
2. Re-scores all keyword opportunities
3. Detects new anomalies and pre-drop signals
4. Processes new reviews through Claude
5. Checks seasonal demand curves (8-week horizon)
6. Creates Asana tasks for top 10 opportunities + critical crawl issues
7. Generates and emails the weekly intelligence report

### Location Page Intelligence
Car rental-specific scoring for every location page:
- Search demand (GSC impressions for all location queries)
- Content depth vs. competitors
- Technical health (crawl issues, word count, schema)
- GBP signals
- Revenue attribution (GA4)

Outputs a prioritised improvement queue with Claude-written content briefs.

### AI Copilot
Natural language interface over all data:
> *"Why did traffic to /car-hire-malaga drop last week?"*  
> *"What are our top 10 revenue opportunities right now?"*  
> *"Which competitor is outranking us most?"*  
> *"What do customers ask most about in reviews?"*

---

## Quick Start

### 1. Install
```bash
git clone https://github.com/frojasriano-bot/SEO-brain.git
cd SEO-brain
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Try the demo (no credentials needed)
```bash
python main.py init
python main.py demo          # seeds realistic car rental data
python main.py dashboard     # opens at http://localhost:8501
```

### 3. Configure credentials
```bash
cp .env.example .env
# Edit .env with your API keys (see SETUP.md for where to get each one)
python main.py setup         # tests every connection
```

### 4. Google OAuth (one-time)
```bash
python -m core.auth_setup    # opens browser, prints refresh token
# Add GOOGLE_REFRESH_TOKEN to .env
```

### 5. First full run
```bash
python main.py pull          # pulls all data sources (~10 min)
python main.py agent         # full analysis + Asana tasks + report
python main.py dashboard     # live dashboard with your real data
```

---

## All CLI Commands

| Command | Description |
|---|---|
| `python main.py init` | Initialise database and directories |
| `python main.py demo` | Seed demo data (no credentials needed) |
| `python main.py setup` | Test all API connections |
| `python main.py pull` | Pull all data sources |
| `python main.py pull gsc` | Pull single source (gsc/ga4/semrush/gbp/reviews) |
| `python main.py score` | Run opportunity scorer |
| `python main.py agent` | Run full autonomous agent |
| `python main.py agent --no-pull` | Agent without fresh data pull |
| `python main.py reviews` | Process and mine reviews with Claude |
| `python main.py import-reviews FILE` | Import reviews from CSV |
| `python main.py crawl` | Run Screaming Frog crawl + import |
| `python main.py import-crawl DIR` | Import Screaming Frog CSV export |
| `python main.py audit-sitemap` | Technical audit via sitemap (no SF licence) |
| `python main.py generate-schema` | Export JSON-LD schema for all location pages |
| `python main.py generate-meta` | Generate bulk title tags + meta descriptions |
| `python main.py seed-keywords` | Load 150+ car rental keywords into DB |
| `python main.py alerts` | Show active alerts |
| `python main.py ask "question"` | Ask the AI copilot |
| `python main.py dashboard` | Launch Streamlit dashboard |
| `python main.py schedule` | Start scheduler (daily pulls + weekly agent) |

---

## Dashboard Views

| View | What you see |
|---|---|
| 🏠 Command Centre | KPI cards, top opportunities, active alerts, traffic trend |
| 🎯 Opportunity Queue | Full ranked list with revenue uplift, filters, Asana status |
| ⚠️ Alerts & Anomalies | Active alerts, pre-drop signals, traffic anomalies |
| 📝 Review Intelligence | Keywords, questions, pain points, topics from 8k reviews |
| 🕷️ Technical Health | Crawl issues by severity, type, and traffic impact |
| 📅 Seasonal Intelligence | Upcoming demand peaks, content calendar alerts |
| 🗺️ Local & GBP | GBP metrics, location performance, review trends |
| 💬 AI Copilot | Natural language Q&A over all your SEO data |
| 🚀 Run Agent | Trigger the autonomous agent from the dashboard |

---

## Data Sources

| Source | What we pull | Frequency |
|---|---|---|
| Google Search Console | Queries, pages, clicks, impressions, CTR, position | Daily |
| Google Analytics 4 | Organic sessions, conversions, revenue by page | Daily |
| Semrush | Keywords, difficulty, competitor rankings, gaps | Weekly |
| Screaming Frog | Technical issues, word count, titles, meta, canonicals | Weekly |
| Google Business Profile | Views, clicks, ratings, reviews | Daily |
| Google Reviews | 5,000+ reviews with ratings and text | On demand |
| Trustpilot | 3,000+ reviews with ratings and text | On demand |
| Asana | Task sync and creation | Real-time |

---

## Requirements

- Python 3.11+
- Screaming Frog SEO Spider (optional — sitemap auditor works without it)
- API access: Google Search Console, GA4, Semrush, Asana, Trustpilot
- Anthropic API key (Claude) — required for AI features

See [SETUP.md](SETUP.md) for full configuration instructions.

---

## Built with

- **Python** — core language
- **SQLite** — unified data store (Postgres-ready)
- **Streamlit + Plotly** — dashboard
- **Claude (Anthropic)** — review mining, opportunity enrichment, copilot, reports
- **APScheduler** — autonomous scheduling
- **Google APIs** — GSC, GA4, GBP
- **Semrush API** — keyword and competitor intelligence
- **Asana API** — task management

---

*Built for Blue Car Rental by the SEO team. Powered by Claude.*
