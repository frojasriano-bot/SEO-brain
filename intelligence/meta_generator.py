"""
Meta Tag Bulk Generator — generates SEO-optimised title tags and meta descriptions
for every location page, vehicle type page, and content page.

Uses Claude to ensure brand voice consistency and keyword inclusion.
Outputs a CSV ready to share with devs or import into a CMS.

Run: python intelligence/meta_generator.py
"""
import csv
import json
import logging
import sys
from datetime import datetime
from pathlib import Path

import anthropic

sys.path.insert(0, str(Path(__file__).parent.parent))
from core.config import cfg
from core.database import db

log = logging.getLogger(__name__)

BRAND = cfg.BRAND_NAME

# ── Page templates ────────────────────────────────────────────────────────────
# (page_type, url_pattern, primary_keyword, secondary_keyword, intent_hint)
PAGE_TEMPLATES = [
    # Location pages — Spain airports
    ("location", "/car-hire-malaga-airport/",    "car hire Malaga airport",   "cheap car hire Malaga",        "Book online, collect at AGP terminal"),
    ("location", "/car-hire-alicante-airport/",  "car hire Alicante airport", "cheap car hire Alicante",      "Book online, collect at ALC terminal"),
    ("location", "/car-hire-tenerife/",          "car hire Tenerife airport", "cheap car hire Tenerife South","Book online, collect at TFS terminal"),
    ("location", "/car-hire-palma-mallorca/",    "car hire Palma airport",    "cheap car hire Mallorca",      "Book online, collect at PMI terminal"),
    ("location", "/car-hire-barcelona/",         "car hire Barcelona",        "cheap car hire Barcelona",     "Airport & city centre pickup"),
    ("location", "/car-hire-ibiza-airport/",     "car hire Ibiza",            "cheap car hire Ibiza",         "Book online, collect at IBZ"),
    ("location", "/car-hire-gran-canaria/",      "car hire Gran Canaria",     "car hire Las Palmas airport",  "Book online, collect at LPA"),
    ("location", "/car-hire-lanzarote/",         "car hire Lanzarote",        "cheap car hire Lanzarote",     "Book online, collect at ACE"),
    ("location", "/car-hire-fuerteventura/",     "car hire Fuerteventura",    "cheap car hire Fuerteventura", "Book online, collect at FUE"),
    # Location — Portugal
    ("location", "/car-hire-faro-airport/",      "car hire Faro airport",     "cheap car hire Algarve",       "Book online, collect at FAO"),
    ("location", "/car-hire-lisbon-airport/",    "car hire Lisbon airport",   "cheap car hire Lisbon",        "Book online, collect at LIS"),
    ("location", "/car-hire-porto-airport/",     "car hire Porto airport",    "cheap car hire Porto",         "Book online, collect at OPO"),
    # Location — Greece
    ("location", "/car-hire-rhodes-airport/",    "car hire Rhodes airport",   "cheap car hire Rhodes",        "Book online, collect at RHO"),
    ("location", "/car-hire-heraklion-airport/", "car hire Heraklion airport","cheap car hire Crete",         "Book online, collect at HER"),
    ("location", "/car-hire-corfu-airport/",     "car hire Corfu airport",    "cheap car hire Corfu",         "Book online, collect at CFU"),
    ("location", "/car-hire-kos-airport/",       "car hire Kos airport",      "cheap car hire Kos",           "Book online, collect at KGS"),
    # Location — Croatia / Malta / Cyprus
    ("location", "/car-hire-dubrovnik-airport/", "car hire Dubrovnik airport","cheap car hire Dubrovnik",     "Book online, collect at DBV"),
    ("location", "/car-hire-split-airport/",     "car hire Split airport",    "cheap car hire Split",         "Book online, collect at SPU"),
    ("location", "/car-hire-malta-airport/",     "car hire Malta airport",    "cheap car hire Malta",         "Book online, collect at MLA"),
    ("location", "/car-hire-paphos-airport/",    "car hire Paphos airport",   "cheap car hire Cyprus",        "Book online, collect at PFO"),
    # Country / hub pages
    ("hub",      "/car-hire/spain/",             "car hire Spain",            "cheap car hire Spain",         "All Spanish locations, airports & cities"),
    ("hub",      "/car-hire/portugal/",          "car hire Portugal",         "cheap car hire Portugal",      "All Portuguese locations & airports"),
    ("hub",      "/car-hire/greece/",            "car hire Greece",           "cheap car hire Greece",        "All Greek islands & mainland airports"),
    # Vehicle type pages
    ("vehicle",  "/suv-hire/",                   "SUV hire Spain",            "4x4 hire Spain",               "All sizes & locations"),
    ("vehicle",  "/electric-car-hire/",          "electric car hire Spain",   "EV rental Spain",              "Zero emission, all major airports"),
    ("vehicle",  "/7-seater-car-hire/",          "7 seater car hire",         "people carrier hire Spain",    "Perfect for families"),
    ("vehicle",  "/van-hire/",                   "van hire Spain",            "minivan hire Spain",           "Short & long term"),
    ("vehicle",  "/automatic-car-hire/",         "automatic car hire Spain",  "automatic rental Spain",       "All airports & locations"),
    ("vehicle",  "/luxury-car-hire/",            "luxury car hire Spain",     "prestige car hire",            "Premium fleet, top locations"),
    ("vehicle",  "/convertible-hire/",           "convertible hire Spain",    "cabriolet hire Spain",         "Summer special"),
    # Customer type pages
    ("audience", "/under-25-car-hire/",          "under 25 car hire",        "young driver car hire Spain",  "No young driver surcharge"),
    ("audience", "/long-term-car-hire/",         "long term car hire Spain",  "monthly car hire Spain",       "Flexible monthly rates"),
    ("audience", "/one-way-car-hire/",           "one way car rental Spain",  "one way car hire",             "Collect & drop at different locations"),
    ("audience", "/corporate-car-hire/",         "corporate car hire Spain",  "business car hire",            "Business accounts available"),
    # Content / blog
    ("blog",     "/blog/car-hire-tips-spain/",   "car hire tips Spain",       "how to hire a car in Spain",   "Guide & advice"),
    ("blog",     "/blog/driving-in-spain/",      "driving in Spain tips",     "Spain driving laws UK licence","Complete guide"),
    ("blog",     "/blog/electric-car-hire-guide/","electric car hire guide",  "EV hire Europe tips",          "Charging, range & advice"),
    ("blog",     "/blog/car-hire-hidden-charges/","car hire hidden charges",  "car hire scams Spain",         "What to watch out for"),
    # Utility
    ("utility",  "/faq/",                        "car hire FAQs",             "car hire questions answered",  "Everything you need to know"),
    ("utility",  "/about/",                      "about Blue Car Rental",     "who are Blue Car Rental",      "Our story & values"),
]


def _build_prompt(pages: list[tuple]) -> str:
    page_list = "\n".join(
        f"{i+1}. [{ptype}] {url} | Primary: '{primary}' | Secondary: '{secondary}' | Context: {hint}"
        for i, (ptype, url, primary, secondary, hint) in enumerate(pages)
    )

    return f"""You are an expert SEO copywriter for {BRAND}, a UK car rental company known for transparent pricing, no hidden charges, and excellent customer service (4.6★ from 5,000+ reviews).

Write SEO-optimised title tags and meta descriptions for these pages.

Rules:
- Title tags: 50-60 characters, include primary keyword near the start
- Meta descriptions: 145-155 characters, include primary keyword, clear CTA, mention competitive differentiator (cheap, no hidden charges, free cancellation, etc.)
- Use natural UK English
- Don't use ALL CAPS
- Each must be unique and page-specific
- For location pages: include the airport/city name prominently
- For vehicle pages: mention the vehicle type and benefit
- For blog pages: hint at the value of reading (guide, tips, advice)
- Brand suffix format: " | {BRAND}" or " — {BRAND}"

PAGES:
{page_list}

Return ONLY a JSON array (no other text):
[
  {{
    "url": "/page-url/",
    "title": "Title Tag Here | {BRAND}",
    "meta_description": "Meta description here."
  }}
]"""


def generate_meta_tags(batch_size: int = 15) -> list[dict]:
    """Generate meta tags for all page templates using Claude."""
    client = anthropic.Anthropic(api_key=cfg.ANTHROPIC_API_KEY)
    all_results = []

    for i in range(0, len(PAGE_TEMPLATES), batch_size):
        batch = PAGE_TEMPLATES[i:i + batch_size]
        log.info("Processing meta batch %d/%d...", i // batch_size + 1,
                 (len(PAGE_TEMPLATES) + batch_size - 1) // batch_size)

        try:
            resp = client.messages.create(
                model=cfg.CLAUDE_MODEL,
                max_tokens=4096,
                messages=[{"role": "user", "content": _build_prompt(batch)}],
                system="Return only valid JSON arrays. No commentary.",
            )

            text = resp.content[0].text.strip()
            start = text.find("[")
            end = text.rfind("]") + 1
            results = json.loads(text[start:end])

            # Enrich with page type and keywords from template
            for j, result in enumerate(results):
                if j < len(batch):
                    result["page_type"] = batch[j][0]
                    result["primary_keyword"] = batch[j][2]
                    result["title_length"] = len(result.get("title", ""))
                    result["meta_length"] = len(result.get("meta_description", ""))
                    result["title_ok"] = 50 <= result["title_length"] <= 60
                    result["meta_ok"] = 145 <= result["meta_length"] <= 155

            all_results.extend(results)

        except Exception as e:
            log.error("Batch %d failed: %s", i // batch_size, e)

    return all_results


def export_to_csv(results: list[dict], output_path: Optional[str] = None) -> str:
    """Export meta tags to CSV."""
    if not output_path:
        ts = datetime.now().strftime("%Y%m%d_%H%M")
        output_path = f"exports/meta_tags_{ts}.csv"

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    fieldnames = ["url", "page_type", "primary_keyword", "title", "title_length",
                  "title_ok", "meta_description", "meta_length", "meta_ok"]

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(results)

    return output_path


def export_to_json(results: list[dict], output_path: Optional[str] = None) -> str:
    if not output_path:
        ts = datetime.now().strftime("%Y%m%d_%H%M")
        output_path = f"exports/meta_tags_{ts}.json"

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    return output_path


def generate_location_meta_only(locations: list[str]) -> list[dict]:
    """Quick generation for a specific list of locations (no Claude needed for simple cases)."""
    results = []
    for loc in locations:
        loc_title = loc.replace("-", " ").title()
        results.append({
            "url": f"/car-hire-{loc.lower().replace(' ', '-')}/",
            "title": f"Car Hire {loc_title} | {BRAND}",
            "meta_description": f"Cheap car hire {loc_title} from {BRAND}. Best prices, no hidden charges, free cancellation. Book online & collect at the airport in minutes.",
            "page_type": "location",
            "primary_keyword": f"car hire {loc.lower()}",
            "title_length": len(f"Car Hire {loc_title} | {BRAND}"),
            "meta_length": len(f"Cheap car hire {loc_title} from {BRAND}. Best prices, no hidden charges, free cancellation. Book online & collect at the airport in minutes."),
        })
    return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    if not cfg.ANTHROPIC_API_KEY:
        print("⚠️  ANTHROPIC_API_KEY not set — generating template-based meta tags instead\n")
        locations = [t[1].replace("/car-hire-", "").replace("/", "") for t in PAGE_TEMPLATES if t[0] == "location"]
        results = generate_location_meta_only(locations)
    else:
        print(f"\n🏷️  Meta Tag Bulk Generator — {BRAND}")
        print(f"   Generating {len(PAGE_TEMPLATES)} page titles & descriptions...\n")
        results = generate_meta_tags()

    csv_path = export_to_csv(results)
    json_path = export_to_json(results)

    issues = [r for r in results if not r.get("title_ok") or not r.get("meta_ok")]
    print(f"\n✅ Generated {len(results)} meta tags")
    print(f"   CSV: {csv_path}")
    print(f"   JSON: {json_path}")
    if issues:
        print(f"\n⚠️  {len(issues)} pages need review (length out of range):")
        for r in issues:
            print(f"   {r['url']} — title: {r.get('title_length')}ch, meta: {r.get('meta_length')}ch")
