"""
Sitemap-based Page Auditor — technical SEO checks using only HTTP requests.
No Screaming Frog licence needed. Fetches your sitemap and audits every URL
for title, meta, H1, word count, canonical, robots, speed signals, and schema.

Run: python intelligence/sitemap_auditor.py
Or:  python main.py audit-sitemap
"""
import json
import logging
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Optional
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).parent.parent))
from core.config import cfg
from core.database import db, init_db

log = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; SEOBrainAuditor/1.0; +https://bluecarrental.com/seo-brain)",
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "en-GB,en;q=0.9",
}
TIMEOUT = 15
MAX_WORKERS = 5


# ── Sitemap fetch ─────────────────────────────────────────────────────────────

def fetch_sitemap_urls(base_url: Optional[str] = None) -> list[str]:
    base = base_url or f"https://www.{cfg.DOMAIN}"
    urls = []
    candidates = [
        f"{base}/sitemap.xml",
        f"{base}/sitemap_index.xml",
        f"{base}/sitemaps/sitemap.xml",
        f"{base}/page-sitemap.xml",
    ]

    for sitemap_url in candidates:
        try:
            resp = requests.get(sitemap_url, headers=HEADERS, timeout=TIMEOUT)
            if resp.status_code != 200:
                continue
            soup = BeautifulSoup(resp.text, "xml")

            # Sitemap index
            sitemaps = soup.find_all("sitemap")
            if sitemaps:
                for sitemap in sitemaps:
                    loc = sitemap.find("loc")
                    if not loc:
                        continue
                    try:
                        inner = requests.get(loc.text, headers=HEADERS, timeout=TIMEOUT)
                        inner_soup = BeautifulSoup(inner.text, "xml")
                        for url_tag in inner_soup.find_all("url"):
                            loc_tag = url_tag.find("loc")
                            if loc_tag:
                                urls.append(loc_tag.text.strip())
                    except Exception:
                        pass
                break

            # Regular sitemap
            for url_tag in soup.find_all("url"):
                loc_tag = url_tag.find("loc")
                if loc_tag:
                    urls.append(loc_tag.text.strip())
            if urls:
                break
        except Exception as e:
            log.debug("Sitemap fetch failed (%s): %s", sitemap_url, e)

    log.info("Found %d URLs in sitemap", len(urls))
    return urls


# ── Page auditor ──────────────────────────────────────────────────────────────

def audit_page(url: str) -> dict:
    """Fetch a single page and extract all SEO signals."""
    result = {
        "url": url,
        "status_code": None,
        "redirect_url": None,
        "title": None,
        "title_length": 0,
        "meta_description": None,
        "meta_desc_length": 0,
        "h1": None,
        "h1_count": 0,
        "h2_count": 0,
        "canonical": None,
        "robots_meta": None,
        "word_count": 0,
        "image_count": 0,
        "images_without_alt": 0,
        "internal_links": 0,
        "external_links": 0,
        "schema_types": [],
        "has_open_graph": False,
        "has_twitter_card": False,
        "response_time_ms": None,
        "issues": [],
    }

    try:
        start = time.time()
        resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT, allow_redirects=True)
        result["response_time_ms"] = int((time.time() - start) * 1000)
        result["status_code"] = resp.status_code

        if resp.url != url:
            result["redirect_url"] = resp.url

        if resp.status_code != 200:
            result["issues"].append(f"{resp.status_code} status code")
            return result

        soup = BeautifulSoup(resp.text, "html.parser")
        domain = urlparse(url).netloc

        # ── Title ──
        title_tag = soup.find("title")
        if title_tag:
            result["title"] = title_tag.text.strip()
            result["title_length"] = len(result["title"])
        else:
            result["issues"].append("Missing title tag")

        if result["title_length"] > 60:
            result["issues"].append(f"Title too long ({result['title_length']} chars)")
        elif result["title_length"] < 30 and result["title_length"] > 0:
            result["issues"].append(f"Title too short ({result['title_length']} chars)")

        # ── Meta description ──
        meta_desc = soup.find("meta", attrs={"name": "description"})
        if meta_desc:
            result["meta_description"] = meta_desc.get("content", "")
            result["meta_desc_length"] = len(result["meta_description"])
        else:
            result["issues"].append("Missing meta description")

        if result["meta_desc_length"] > 160:
            result["issues"].append(f"Meta description too long ({result['meta_desc_length']} chars)")
        elif result["meta_desc_length"] < 50 and result["meta_desc_length"] > 0:
            result["issues"].append(f"Meta description too short ({result['meta_desc_length']} chars)")

        # ── Headings ──
        h1s = soup.find_all("h1")
        result["h1_count"] = len(h1s)
        result["h1"] = h1s[0].text.strip() if h1s else None
        result["h2_count"] = len(soup.find_all("h2"))

        if not h1s:
            result["issues"].append("Missing H1")
        elif len(h1s) > 1:
            result["issues"].append(f"Multiple H1s ({len(h1s)})")

        # ── Canonical ──
        canonical = soup.find("link", rel="canonical")
        result["canonical"] = canonical["href"] if canonical else None
        if not canonical:
            result["issues"].append("Missing canonical tag")

        # ── Robots ──
        robots = soup.find("meta", attrs={"name": "robots"})
        result["robots_meta"] = robots.get("content", "") if robots else None
        if result["robots_meta"] and "noindex" in result["robots_meta"].lower():
            result["issues"].append("Page is noindex")

        # ── Word count ──
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        text = soup.get_text(separator=" ")
        words = [w for w in text.split() if len(w) > 2]
        result["word_count"] = len(words)

        if result["word_count"] < 300:
            result["issues"].append(f"Thin content ({result['word_count']} words)")
        elif result["word_count"] < 600:
            result["issues"].append(f"Low word count ({result['word_count']} words)")

        # ── Images ──
        images = soup.find_all("img")
        result["image_count"] = len(images)
        result["images_without_alt"] = sum(1 for img in images if not img.get("alt"))
        if result["images_without_alt"] > 0:
            result["issues"].append(f"{result['images_without_alt']} images missing alt text")

        # ── Links ──
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if href.startswith("http") and domain not in href:
                result["external_links"] += 1
            elif not href.startswith("mailto:") and not href.startswith("tel:"):
                result["internal_links"] += 1

        # ── Schema ──
        schemas = soup.find_all("script", type="application/ld+json")
        for s in schemas:
            try:
                data = json.loads(s.string or "{}")
                types = data.get("@type", [])
                if isinstance(types, str):
                    types = [types]
                graph = data.get("@graph", [])
                for node in graph:
                    types.extend(node.get("@type", []) if isinstance(node.get("@type"), list) else [node.get("@type", "")])
                result["schema_types"].extend([t for t in types if t])
            except Exception:
                pass

        if not result["schema_types"]:
            result["issues"].append("No structured data / schema markup")

        # ── Open Graph / Twitter ──
        result["has_open_graph"] = bool(soup.find("meta", property="og:title"))
        result["has_twitter_card"] = bool(soup.find("meta", attrs={"name": "twitter:card"}))
        if not result["has_open_graph"]:
            result["issues"].append("Missing Open Graph tags")

        # ── Speed signal ──
        if result["response_time_ms"] > 3000:
            result["issues"].append(f"Slow server response ({result['response_time_ms']}ms)")

    except requests.Timeout:
        result["issues"].append("Page timed out")
    except Exception as e:
        result["issues"].append(f"Fetch error: {str(e)[:60]}")

    return result


def audit_site(
    base_url: Optional[str] = None,
    url_limit: int = 200,
    workers: int = MAX_WORKERS,
    delay: float = 0.3,
) -> list[dict]:
    """Audit all pages in the sitemap concurrently."""
    urls = fetch_sitemap_urls(base_url)[:url_limit]
    if not urls:
        log.warning("No URLs to audit")
        return []

    log.info("Auditing %d pages...", len(urls))
    results = []
    crawl_date = datetime.now().strftime("%Y-%m-%d")

    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {executor.submit(audit_page, url): url for url in urls}
        for i, future in enumerate(as_completed(futures)):
            result = future.result()
            results.append(result)
            if (i + 1) % 10 == 0:
                log.info("  Audited %d/%d pages", i + 1, len(urls))
            time.sleep(delay)

    # Save to DB
    init_db()
    records = []
    for page in results:
        for issue in page.get("issues", []) or ["No issues"]:
            if issue == "No issues" and len(page.get("issues", [])) > 0:
                continue
            severity = _issue_severity(issue)
            records.append((
                crawl_date, page["url"], issue, None, severity,
                page["status_code"], page["title"], page["meta_description"],
                page["word_count"], None,
            ))

    if records:
        with db() as conn:
            conn.executemany(
                """INSERT OR REPLACE INTO crawl_issues
                   (crawl_date, url, issue_type, issue_detail, severity,
                    http_status, title, meta_description, word_count, page_speed_score)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                records,
            )
        log.info("Saved %d crawl issues to database", len(records))

    log.info("Audit complete: %d pages, %d issues",
             len(results), sum(len(r.get("issues", [])) for r in results))
    return results


def _issue_severity(issue: str) -> str:
    if any(x in issue for x in ["noindex", "404", "500", "timed out"]):
        return "critical"
    if any(x in issue for x in ["Missing title", "Missing H1", "Multiple H1"]):
        return "high"
    if any(x in issue for x in ["Missing meta", "Missing canonical", "Thin content"]):
        return "medium"
    return "low"


def print_audit_summary(results: list[dict]):
    total = len(results)
    with_issues = sum(1 for r in results if r.get("issues"))
    total_issues = sum(len(r.get("issues", [])) for r in results)

    issue_counts: dict[str, int] = {}
    for r in results:
        for issue in r.get("issues", []):
            issue_type = re.sub(r"\(.*?\)", "", issue).strip()
            issue_counts[issue_type] = issue_counts.get(issue_type, 0) + 1

    print(f"\n{'='*60}")
    print(f"SITEMAP AUDIT SUMMARY — {cfg.DOMAIN}")
    print(f"{'='*60}")
    print(f"  Pages audited:    {total}")
    print(f"  Pages with issues: {with_issues} ({with_issues/max(total,1)*100:.0f}%)")
    print(f"  Total issues:     {total_issues}")
    print(f"\n  Top issues:")
    for issue, count in sorted(issue_counts.items(), key=lambda x: -x[1])[:10]:
        print(f"    {count:>4}x  {issue}")

    thin = [r for r in results if r.get("word_count", 0) < 300]
    no_schema = [r for r in results if not r.get("schema_types")]
    slow = [r for r in results if (r.get("response_time_ms") or 0) > 2000]

    print(f"\n  Thin content pages (<300 words): {len(thin)}")
    print(f"  Pages without schema markup:     {len(no_schema)}")
    print(f"  Slow pages (>2s response):        {len(slow)}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    import logging
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

    print(f"\n🕷️  SEO Brain Sitemap Auditor")
    print(f"   Target: https://www.{cfg.DOMAIN}")
    print(f"   (fetches sitemap, audits up to 200 pages)\n")

    results = audit_site(url_limit=200, workers=5)
    print_audit_summary(results)

    print("Results saved to database. View in dashboard or run:")
    print("  python main.py dashboard → Technical Health tab")
