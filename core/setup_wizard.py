"""
SEO Brain — Setup Wizard & Connection Tester.
Validates every API credential before the first real run.

Run: python core/setup_wizard.py
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.config import cfg

PASS = "✅"
FAIL = "❌"
WARN = "⚠️ "
INFO = "ℹ️ "


def _test(name: str, fn) -> bool:
    print(f"  Testing {name}...", end=" ", flush=True)
    try:
        fn()
        print(PASS)
        return True
    except Exception as e:
        print(f"{FAIL}  {str(e)[:80]}")
        return False


def check_env_vars() -> dict[str, bool]:
    print("\n📋 Checking .env configuration...")
    required = {
        "GOOGLE_CLIENT_ID": cfg.GOOGLE_CLIENT_ID,
        "GOOGLE_CLIENT_SECRET": cfg.GOOGLE_CLIENT_SECRET,
        "GOOGLE_REFRESH_TOKEN": cfg.GOOGLE_REFRESH_TOKEN,
        "GSC_SITE_URL": cfg.GSC_SITE_URL,
        "GA4_PROPERTY_ID": cfg.GA4_PROPERTY_ID,
        "SEMRUSH_API_KEY": cfg.SEMRUSH_API_KEY,
        "ASANA_PAT": cfg.ASANA_PAT,
        "ASANA_PROJECT_ID": cfg.ASANA_PROJECT_ID,
        "ANTHROPIC_API_KEY": cfg.ANTHROPIC_API_KEY,
    }
    optional = {
        "TRUSTPILOT_API_KEY": cfg.TRUSTPILOT_API_KEY,
        "GBP_ACCOUNT_ID": cfg.GBP_ACCOUNT_ID,
        "SLACK_WEBHOOK_URL": cfg.SLACK_WEBHOOK_URL,
        "OPENAI_API_KEY": cfg.OPENAI_API_KEY,
    }

    results = {}
    for key, value in required.items():
        ok = bool(value and len(value) > 4)
        results[key] = ok
        status = PASS if ok else FAIL
        print(f"  {status} {key}")

    print(f"\n  Optional:")
    for key, value in optional.items():
        ok = bool(value and len(value) > 4)
        results[key] = ok
        status = PASS if ok else WARN
        print(f"  {status} {key}")

    return results


def test_google_auth() -> bool:
    print("\n🔑 Testing Google Authentication...")
    if not all([cfg.GOOGLE_CLIENT_ID, cfg.GOOGLE_CLIENT_SECRET, cfg.GOOGLE_REFRESH_TOKEN]):
        print(f"  {FAIL} Google credentials not set. Run: python -m core.auth_setup")
        return False

    return _test("Google OAuth token refresh", lambda: (
        __import__("google.oauth2.credentials", fromlist=["Credentials"])
        .Credentials(
            token=None,
            refresh_token=cfg.GOOGLE_REFRESH_TOKEN,
            client_id=cfg.GOOGLE_CLIENT_ID,
            client_secret=cfg.GOOGLE_CLIENT_SECRET,
            token_uri="https://oauth2.googleapis.com/token",
            scopes=["https://www.googleapis.com/auth/webmasters.readonly"],
        ).refresh(__import__("google.auth.transport.requests", fromlist=["Request"]).Request())
    ))


def test_gsc() -> bool:
    print("\n🔍 Testing Google Search Console...")
    if not cfg.GOOGLE_REFRESH_TOKEN:
        print(f"  {WARN} Skipped — no Google auth")
        return False

    def _check():
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
        creds = Credentials(
            token=None, refresh_token=cfg.GOOGLE_REFRESH_TOKEN,
            client_id=cfg.GOOGLE_CLIENT_ID, client_secret=cfg.GOOGLE_CLIENT_SECRET,
            token_uri="https://oauth2.googleapis.com/token",
            scopes=["https://www.googleapis.com/auth/webmasters.readonly"],
        )
        svc = build("searchconsole", "v1", credentials=creds, cache_discovery=False)
        sites = svc.sites().list().execute()
        found = any(
            s.get("siteUrl", "").rstrip("/") == cfg.GSC_SITE_URL.rstrip("/")
            for s in sites.get("siteEntry", [])
        )
        if not found:
            raise ValueError(f"Site '{cfg.GSC_SITE_URL}' not found in your GSC account")

    return _test(f"GSC site access ({cfg.GSC_SITE_URL})", _check)


def test_ga4() -> bool:
    print("\n📊 Testing Google Analytics 4...")
    if not cfg.GA4_PROPERTY_ID:
        print(f"  {WARN} GA4_PROPERTY_ID not set")
        return False

    def _check():
        from google.analytics.data_v1beta import BetaAnalyticsDataClient
        from google.analytics.data_v1beta.types import RunReportRequest, DateRange, Dimension, Metric
        from google.oauth2.credentials import Credentials
        creds = Credentials(
            token=None, refresh_token=cfg.GOOGLE_REFRESH_TOKEN,
            client_id=cfg.GOOGLE_CLIENT_ID, client_secret=cfg.GOOGLE_CLIENT_SECRET,
            token_uri="https://oauth2.googleapis.com/token",
            scopes=["https://www.googleapis.com/auth/analytics.readonly"],
        )
        client = BetaAnalyticsDataClient(credentials=creds)
        client.run_report(RunReportRequest(
            property=f"properties/{cfg.GA4_PROPERTY_ID}",
            date_ranges=[DateRange(start_date="yesterday", end_date="yesterday")],
            dimensions=[Dimension(name="date")],
            metrics=[Metric(name="sessions")],
            limit=1,
        ))

    return _test(f"GA4 property access ({cfg.GA4_PROPERTY_ID})", _check)


def test_semrush() -> bool:
    print("\n📈 Testing Semrush API...")
    if not cfg.SEMRUSH_API_KEY:
        print(f"  {FAIL} SEMRUSH_API_KEY not set")
        return False

    def _check():
        import requests
        resp = requests.get(
            "https://api.semrush.com",
            params={"type": "domain_organic", "domain": cfg.DOMAIN,
                    "database": cfg.SEMRUSH_DB, "display_limit": 1, "key": cfg.SEMRUSH_API_KEY},
            timeout=10,
        )
        if "ERROR" in resp.text:
            raise ValueError(resp.text[:100])

    return _test("Semrush API key + domain access", _check)


def test_asana() -> bool:
    print("\n📋 Testing Asana...")
    if not cfg.ASANA_PAT:
        print(f"  {FAIL} ASANA_PAT not set")
        return False

    def _check():
        import asana
        configuration = asana.Configuration()
        configuration.access_token = cfg.ASANA_PAT
        api_client = asana.ApiClient(configuration)
        users_api = asana.UsersApi(api_client)
        users_api.get_user("me", {})

    def _check_project():
        import asana
        configuration = asana.Configuration()
        configuration.access_token = cfg.ASANA_PAT
        api_client = asana.ApiClient(configuration)
        projects_api = asana.ProjectsApi(api_client)
        projects_api.get_project(cfg.ASANA_PROJECT_ID, {})

    ok = _test("Asana API authentication", _check)
    if ok and cfg.ASANA_PROJECT_ID:
        _test(f"Asana project access ({cfg.ASANA_PROJECT_ID})", _check_project)
    return ok


def test_anthropic() -> bool:
    print("\n🤖 Testing Claude (Anthropic) API...")
    if not cfg.ANTHROPIC_API_KEY:
        print(f"  {FAIL} ANTHROPIC_API_KEY not set")
        return False

    def _check():
        import anthropic
        client = anthropic.Anthropic(api_key=cfg.ANTHROPIC_API_KEY)
        resp = client.messages.create(
            model=cfg.CLAUDE_MODEL,
            max_tokens=10,
            messages=[{"role": "user", "content": "Say OK"}],
        )
        assert resp.content[0].text

    return _test(f"Anthropic API ({cfg.CLAUDE_MODEL})", _check)


def test_trustpilot() -> bool:
    print("\n⭐ Testing Trustpilot API...")
    if not cfg.TRUSTPILOT_API_KEY:
        print(f"  {WARN} Skipped — TRUSTPILOT_API_KEY not set")
        return False

    def _check():
        import requests
        resp = requests.get(
            f"https://api.trustpilot.com/v1/business-units/{cfg.TRUSTPILOT_BUSINESS_UNIT_ID}",
            headers={"apikey": cfg.TRUSTPILOT_API_KEY},
            timeout=10,
        )
        resp.raise_for_status()

    return _test("Trustpilot API key + business unit", _check)


def test_database() -> bool:
    print("\n💾 Testing database...")

    def _check():
        from core.database import init_db, db
        init_db()
        with db() as conn:
            conn.execute("SELECT COUNT(*) FROM opportunities").fetchone()

    return _test("SQLite database init + read", _check)


def test_screaming_frog() -> bool:
    print("\n🕷️  Checking Screaming Frog CLI...")
    from pathlib import Path
    sf_path = Path(cfg.SF_CLI_PATH)
    if sf_path.exists():
        print(f"  {PASS} Found at {cfg.SF_CLI_PATH}")
        return True
    else:
        print(f"  {WARN} Not found at {cfg.SF_CLI_PATH}")
        print(f"       Install from https://www.screamingfrog.co.uk/seo-spider/")
        print(f"       Or set SCREAMING_FROG_CLI_PATH in .env")
        return False


def run_all_tests() -> dict[str, bool]:
    print("\n" + "=" * 60)
    print(f"🧠 SEO Brain — Setup Wizard")
    print(f"   {cfg.BRAND_NAME} | {cfg.DOMAIN}")
    print("=" * 60)

    results = {}
    results["env_vars"] = all(check_env_vars().values())
    results["database"] = test_database()
    results["google_auth"] = test_google_auth()
    results["gsc"] = test_gsc()
    results["ga4"] = test_ga4()
    results["semrush"] = test_semrush()
    results["asana"] = test_asana()
    results["anthropic"] = test_anthropic()
    results["trustpilot"] = test_trustpilot()
    results["screaming_frog"] = test_screaming_frog()

    # ── Summary ───────────────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    passed = sum(results.values())
    total = len(results)

    for service, ok in results.items():
        print(f"  {PASS if ok else FAIL} {service}")

    print(f"\n  {passed}/{total} checks passed")

    if passed == total:
        print(f"\n  🚀 All systems go! Run the full agent with:")
        print(f"     python main.py agent")
    elif results.get("database") and results.get("anthropic"):
        print(f"\n  ⚡ Core systems ready. You can run the demo:")
        print(f"     python data/seed_demo.py")
        print(f"     python main.py dashboard")
        if not results.get("gsc"):
            print(f"\n  Next: Set up Google credentials:")
            print(f"     python -m core.auth_setup")
    else:
        print(f"\n  📖 See SETUP.md for configuration instructions")

    return results


if __name__ == "__main__":
    run_all_tests()
