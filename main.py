#!/usr/bin/env python3
"""
SEO Brain — CLI entry point.

Usage:
  python main.py init                  # Initialise database
  python main.py pull                  # Pull all data sources
  python main.py pull gsc              # Pull specific source
  python main.py score                 # Run opportunity scorer
  python main.py agent                 # Run full autonomous agent
  python main.py agent --no-pull       # Agent without fresh data pull
  python main.py agent --no-tasks      # Agent without Asana task creation
  python main.py reviews               # Process unprocessed reviews
  python main.py import-reviews FILE   # Import reviews from CSV
  python main.py crawl                 # Run + import Screaming Frog crawl
  python main.py import-crawl DIR      # Import crawl export directory
  python main.py alerts                # Show active alerts
  python main.py ask "QUESTION"        # Ask the AI copilot
  python main.py dashboard             # Launch Streamlit dashboard
  python main.py schedule              # Start the scheduler
"""
import argparse
import logging
import subprocess
import sys
from pathlib import Path

from core.config import cfg
from core.database import init_db

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=getattr(logging, cfg.DATA_COLLECTION.get("log_level", "INFO"), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(cfg.LOGS_DIR / "seo_brain.log", encoding="utf-8"),
    ],
)
log = logging.getLogger("seo_brain")


def cmd_init(args):
    cfg.DATA_DIR.mkdir(parents=True, exist_ok=True)
    cfg.LOGS_DIR.mkdir(parents=True, exist_ok=True)
    cfg.EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    init_db()
    print("✅ SEO Brain initialised.")
    print(f"   Database: {cfg.DATABASE_PATH}")
    print(f"   Config:   {cfg.ROOT / 'config.yaml'}")
    print(f"\nNext steps:")
    print("  1. Copy .env.example to .env and fill in your API credentials")
    print("  2. Run: python main.py pull")
    print("  3. Run: python main.py agent")
    print("  4. Run: python main.py dashboard")


def cmd_pull(args):
    source = getattr(args, "source", None)
    init_db()

    if source in (None, "gsc"):
        from connectors.gsc import pull_gsc
        rows = pull_gsc()
        print(f"✅ GSC: {rows:,} rows")

    if source in (None, "ga4"):
        from connectors.ga4 import pull_ga4
        rows = pull_ga4()
        print(f"✅ GA4: {rows:,} rows")

    if source in (None, "semrush"):
        from connectors.semrush import pull_domain_keywords, pull_all_competitors
        rows = pull_domain_keywords()
        print(f"✅ Semrush domain: {rows:,} keywords")
        rows = pull_all_competitors()
        print(f"✅ Semrush gaps: {rows:,} keywords")

    if source in (None, "gbp"):
        from connectors.gbp import pull_gbp_insights
        rows = pull_gbp_insights()
        print(f"✅ GBP: {rows:,} metrics")

    if source in (None, "reviews"):
        from connectors.reviews import pull_google_reviews, pull_trustpilot_reviews
        rows = pull_google_reviews()
        print(f"✅ Google reviews: {rows:,}")
        rows = pull_trustpilot_reviews()
        print(f"✅ Trustpilot reviews: {rows:,}")


def cmd_score(args):
    init_db()
    from intelligence.opportunity_scorer import OpportunityScorer, enrich_top_opportunities
    scorer = OpportunityScorer()
    scored = scorer.run(500)
    print(f"✅ Scored {len(scored):,} opportunities")
    print(f"\nTop 10 Opportunities:")
    print(f"{'Keyword':<40} {'Pos':>5} {'Vol':>8} {'Score':>7} {'Rev Uplift':>12}")
    print("-" * 80)
    for o in scored[:10]:
        print(
            f"{o['keyword']:<40} "
            f"{str(o.get('current_position','—')):>5} "
            f"{o.get('search_volume',0):>8,} "
            f"{o['opp_score']:>7.1f} "
            f"£{o.get('estimated_rev_uplift',0):>10,.0f}"
        )

    print("\nEnriching top 10 with Claude recommendations...")
    enrich_top_opportunities(10)
    print("✅ Enrichment complete")


def cmd_agent(args):
    init_db()
    from agents.autonomous_agent import run_weekly_agent
    pull = not getattr(args, "no_pull", False)
    tasks = not getattr(args, "no_tasks", False)
    report = run_weekly_agent(pull_data=pull, create_tasks=tasks)
    print("\n" + "=" * 70)
    print("WEEKLY INTELLIGENCE REPORT")
    print("=" * 70)
    print(report)


def cmd_reviews(args):
    init_db()
    from intelligence.review_miner import process_reviews, generate_faq_content, get_review_summary_stats
    count = process_reviews(limit=500)
    print(f"✅ Processed {count} reviews")
    print("Generating FAQ content...")
    faqs = generate_faq_content(limit=15)
    print(f"✅ Generated {len(faqs)} FAQ briefs")
    stats = get_review_summary_stats()
    print(f"\nReview Stats:")
    print(f"  Total: {stats.get('total',0):,}")
    print(f"  Processed: {stats.get('processed',0):,}")
    print(f"  Avg Rating: {stats.get('avg_rating',0):.1f}")
    print(f"  Google: {stats.get('google_count',0):,} | Trustpilot: {stats.get('trustpilot_count',0):,}")


def cmd_import_reviews(args):
    init_db()
    from connectors.reviews import import_reviews_from_csv
    rows = import_reviews_from_csv(args.file, source=getattr(args, "source_name", "csv"))
    print(f"✅ Imported {rows:,} reviews from {args.file}")


def cmd_crawl(args):
    init_db()
    from connectors.screaming_frog import run_crawl, import_crawl_export
    print("Starting Screaming Frog crawl...")
    export_dir = run_crawl()
    print(f"Crawl complete. Importing from {export_dir}...")
    rows = import_crawl_export(export_dir)
    print(f"✅ Imported {rows:,} issues")


def cmd_import_crawl(args):
    init_db()
    from connectors.screaming_frog import import_crawl_export
    rows = import_crawl_export(Path(args.directory))
    print(f"✅ Imported {rows:,} crawl issues")


def cmd_alerts(args):
    from intelligence.anomaly_detector import get_unacknowledged_alerts
    alerts = get_unacknowledged_alerts(limit=20)
    if not alerts:
        print("✅ No active alerts")
        return
    print(f"\n{'SEV':<10} {'TYPE':<20} {'TITLE':<50}")
    print("-" * 80)
    for a in alerts:
        print(f"{a['severity']:<10} {a['alert_type']:<20} {a['title'][:50]}")


def cmd_ask(args):
    init_db()
    from agents.copilot import quick_ask
    print(f"\n🧠 SEO Brain Copilot\n")
    answer = quick_ask(args.question)
    print(answer)


def cmd_dashboard(args):
    subprocess.run([
        sys.executable, "-m", "streamlit", "run",
        str(cfg.ROOT / "dashboard" / "app.py"),
        "--server.port", "8501",
        "--theme.base", "dark",
    ])


def cmd_schedule(args):
    from apscheduler.schedulers.blocking import BlockingScheduler
    from apscheduler.triggers.cron import CronTrigger
    from agents.autonomous_agent import run_weekly_agent
    from connectors.gsc import pull_gsc
    from connectors.ga4 import pull_ga4

    scheduler = BlockingScheduler()

    # Daily data pull at 6am
    scheduler.add_job(pull_gsc, CronTrigger.from_crontab("0 6 * * *"), id="gsc_daily")
    scheduler.add_job(pull_ga4, CronTrigger.from_crontab("0 6 * * *"), id="ga4_daily")

    # Weekly full agent run — Monday 7am
    scheduler.add_job(
        lambda: run_weekly_agent(pull_data=True, create_tasks=True),
        CronTrigger.from_crontab("0 7 * * 1"),
        id="weekly_agent",
    )

    print("✅ Scheduler started:")
    print("  - Daily data pull:    06:00 every day")
    print("  - Weekly agent run:   07:00 every Monday")
    print("\nPress Ctrl+C to stop.\n")

    try:
        scheduler.start()
    except KeyboardInterrupt:
        print("\nScheduler stopped.")


# ── CLI ───────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        description="SEO Brain — Autonomous SEO Operating System for Blue Car Rental",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("init", help="Initialise database and directories")

    pull_p = sub.add_parser("pull", help="Pull data from sources")
    pull_p.add_argument("source", nargs="?", choices=["gsc","ga4","semrush","gbp","reviews"],
                        help="Specific source (default: all)")

    sub.add_parser("score", help="Run opportunity scorer")

    agent_p = sub.add_parser("agent", help="Run autonomous agent")
    agent_p.add_argument("--no-pull", action="store_true", help="Skip data pulls")
    agent_p.add_argument("--no-tasks", action="store_true", help="Skip Asana task creation")

    sub.add_parser("reviews", help="Process and mine reviews")

    import_p = sub.add_parser("import-reviews", help="Import reviews from CSV")
    import_p.add_argument("file", help="Path to CSV file")
    import_p.add_argument("--source-name", default="csv", help="Source label (google/trustpilot/csv)")

    sub.add_parser("crawl", help="Run Screaming Frog crawl and import")

    crawl_p = sub.add_parser("import-crawl", help="Import Screaming Frog CSV export")
    crawl_p.add_argument("directory", help="Path to Screaming Frog export directory")

    sub.add_parser("alerts", help="Show active alerts")
    sub.add_parser("demo", help="Seed demo data (no API keys needed)")
    sub.add_parser("setup", help="Run setup wizard & test all API connections")
    sub.add_parser("audit-sitemap", help="Audit all pages via sitemap (no Screaming Frog needed)")
    sub.add_parser("generate-schema", help="Generate JSON-LD schema for all location pages")
    sub.add_parser("generate-meta", help="Generate bulk title tags & meta descriptions")
    sub.add_parser("seed-keywords", help="Seed 150+ car rental keyword library")

    ask_p = sub.add_parser("ask", help="Ask the AI copilot")
    ask_p.add_argument("question", help='Question in quotes, e.g. "What are our top opportunities?"')

    sub.add_parser("dashboard", help="Launch Streamlit dashboard")
    sub.add_parser("schedule", help="Start the scheduler (daily pulls + weekly agent)")

    args = parser.parse_args()

    def cmd_demo(args):
        init_db()
        from data.seed_demo import main as seed_main
        seed_main()

    def cmd_setup(args):
        from core.setup_wizard import run_all_tests
        run_all_tests()

    def cmd_audit_sitemap(args):
        from intelligence.sitemap_auditor import audit_site, print_audit_summary
        results = audit_site()
        print_audit_summary(results)

    def cmd_generate_schema(args):
        from intelligence.schema_toolkit import export_schemas_to_file
        export_schemas_to_file("exports/schemas")

    def cmd_generate_meta(args):
        from intelligence.meta_generator import generate_meta_tags, export_to_csv
        results = generate_meta_tags()
        path = export_to_csv(results)
        print(f"✅ {len(results)} meta tags generated → {path}")

    def cmd_seed_keywords(args):
        from data.keyword_seeds import load_seeds
        load_seeds()

    commands = {
        "init": cmd_init,
        "pull": cmd_pull,
        "score": cmd_score,
        "agent": cmd_agent,
        "reviews": cmd_reviews,
        "import-reviews": cmd_import_reviews,
        "crawl": cmd_crawl,
        "import-crawl": cmd_import_crawl,
        "alerts": cmd_alerts,
        "ask": cmd_ask,
        "dashboard": cmd_dashboard,
        "schedule": cmd_schedule,
        "demo": cmd_demo,
        "setup": cmd_setup,
        "audit-sitemap": cmd_audit_sitemap,
        "generate-schema": cmd_generate_schema,
        "generate-meta": cmd_generate_meta,
        "seed-keywords": cmd_seed_keywords,
    }

    if args.command in commands:
        commands[args.command](args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
