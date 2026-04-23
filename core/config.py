from pathlib import Path
import os
import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).parent.parent
load_dotenv(ROOT / ".env")


def _yaml() -> dict:
    with open(ROOT / "config.yaml") as f:
        return yaml.safe_load(f)


_cfg = _yaml()


class Config:
    # Paths
    ROOT = ROOT
    DATA_DIR = ROOT / "data"
    LOGS_DIR = ROOT / "logs"
    EXPORTS_DIR = ROOT / "exports"
    DATABASE_PATH = ROOT / os.getenv("DATABASE_PATH", "data/seo_brain.db")

    # Brand
    BRAND = _cfg["brand"]
    DOMAIN = _cfg["brand"]["domain"]
    BRAND_NAME = _cfg["brand"]["name"]
    MARKETS = _cfg["brand"]["markets"]
    COMPETITORS = _cfg["targets"]["top_competitors"]
    KEY_LOCATIONS = _cfg["targets"]["key_location_hubs"]

    # Google
    GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID")
    GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET")
    GOOGLE_REFRESH_TOKEN = os.getenv("GOOGLE_REFRESH_TOKEN")
    GSC_SITE_URL = os.getenv("GSC_SITE_URL", f"https://www.{_cfg['brand']['domain']}/")
    GA4_PROPERTY_ID = os.getenv("GA4_PROPERTY_ID")
    GBP_ACCOUNT_ID = os.getenv("GBP_ACCOUNT_ID")
    GBP_LOCATION_ID = os.getenv("GBP_LOCATION_ID")

    # Semrush
    SEMRUSH_API_KEY = os.getenv("SEMRUSH_API_KEY")
    SEMRUSH_DB = _cfg["data_collection"]["semrush_database"]

    # Asana
    ASANA_PAT = os.getenv("ASANA_PAT")
    ASANA_PROJECT_ID = os.getenv("ASANA_PROJECT_ID")
    ASANA_WORKSPACE_ID = os.getenv("ASANA_WORKSPACE_ID")

    # AI
    ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    CLAUDE_MODEL = "claude-sonnet-4-6"

    # Trustpilot
    TRUSTPILOT_API_KEY = os.getenv("TRUSTPILOT_API_KEY")
    TRUSTPILOT_BUSINESS_UNIT_ID = os.getenv("TRUSTPILOT_BUSINESS_UNIT_ID")

    # Screaming Frog
    SF_CLI_PATH = os.getenv(
        "SCREAMING_FROG_CLI_PATH",
        "/Applications/Screaming Frog SEO Spider.app/Contents/MacOS/ScreamingFrogSEOSpider",
    )

    # Slack
    SLACK_WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL")
    SLACK_CHANNEL = os.getenv("SLACK_CHANNEL", "#seo-brain")

    # Scoring weights
    SCORING = _cfg["opportunity_scoring"]
    ALERTS = _cfg["alerts"]
    REVIEW_MINING = _cfg["review_mining"]
    DATA_COLLECTION = _cfg["data_collection"]


cfg = Config()
