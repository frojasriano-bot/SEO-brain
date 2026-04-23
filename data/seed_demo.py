"""
Demo data seeder — populates the database with realistic car rental SEO data
so the dashboard looks fully operational before any API credentials are set up.

Run: python data/seed_demo.py

Generates ~3,000 rows across all tables using real car rental keywords,
realistic position curves, seasonal patterns, and review extracts.
"""
import json
import math
import random
import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.database import init_db, db
from core.config import cfg

random.seed(42)

# ── Real car rental keyword set ────────────────────────────────────────────────
SEED_KEYWORDS = [
    # High volume — airport combos
    ("car hire malaga airport", 18500, 62, 3.2, "Transactional"),
    ("car hire alicante airport", 14800, 58, 3.0, "Transactional"),
    ("car hire tenerife airport", 12200, 55, 2.8, "Transactional"),
    ("car hire faro airport", 9800, 51, 2.6, "Transactional"),
    ("car hire barcelona airport", 8900, 64, 3.4, "Transactional"),
    ("car hire rhodes airport", 7600, 48, 2.5, "Transactional"),
    ("car hire heraklion airport", 6800, 45, 2.4, "Transactional"),
    ("car hire lisbon airport", 6200, 52, 2.7, "Transactional"),
    ("car hire palma airport", 11200, 59, 3.1, "Transactional"),
    ("car hire lanzarote airport", 5800, 43, 2.3, "Transactional"),
    ("car hire gran canaria airport", 6400, 46, 2.5, "Transactional"),
    ("car hire ibiza airport", 5200, 47, 2.8, "Transactional"),
    ("car hire malta airport", 4800, 41, 2.2, "Transactional"),
    ("car hire paphos airport", 3900, 38, 2.0, "Transactional"),
    ("car hire dubrovnik airport", 4200, 44, 2.3, "Transactional"),
    # Generic high intent
    ("cheap car hire malaga", 8200, 55, 2.9, "Transactional"),
    ("cheap car hire alicante", 6800, 52, 2.7, "Transactional"),
    ("cheap car hire tenerife", 5600, 48, 2.5, "Transactional"),
    ("car rental spain", 22000, 71, 4.2, "Transactional"),
    ("car rental portugal", 12400, 65, 3.8, "Transactional"),
    ("car rental greece", 18800, 68, 4.0, "Transactional"),
    ("car hire spain", 19500, 70, 4.1, "Transactional"),
    # Vehicle types
    ("suv hire malaga", 2400, 38, 2.1, "Transactional"),
    ("electric car hire spain", 3800, 42, 2.4, "Commercial"),
    ("van hire malaga", 1800, 35, 1.9, "Transactional"),
    ("luxury car hire malaga", 1200, 41, 3.2, "Transactional"),
    ("7 seater car hire malaga", 2800, 39, 2.2, "Transactional"),
    ("convertible hire malaga", 900, 34, 2.8, "Transactional"),
    ("electric car rental spain", 4200, 44, 2.5, "Commercial"),
    ("hybrid car hire", 2600, 40, 2.2, "Commercial"),
    # Comparison / commercial intent
    ("best car hire spain", 9400, 60, 2.0, "Commercial"),
    ("compare car hire malaga", 4200, 52, 1.8, "Commercial"),
    ("car hire deals spain", 6800, 54, 2.4, "Commercial"),
    ("cheapest car hire in spain", 7600, 56, 2.3, "Commercial"),
    # Traveller types
    ("under 25 car hire spain", 3400, 42, 2.1, "Transactional"),
    ("young driver car hire", 2800, 40, 2.0, "Transactional"),
    ("corporate car hire spain", 1600, 38, 3.5, "Commercial"),
    ("family car hire spain", 4200, 45, 2.3, "Transactional"),
    # Terms / insurance
    ("car hire excess insurance", 5600, 48, 2.8, "Commercial"),
    ("car hire deposit spain", 3200, 35, 1.5, "Informational"),
    ("car hire fuel policy", 2800, 32, 1.2, "Informational"),
    ("one way car rental spain", 2400, 44, 2.6, "Transactional"),
    ("long term car hire", 3800, 46, 2.8, "Transactional"),
    # Informational
    ("car hire tips spain", 1200, 28, 0.8, "Informational"),
    ("driving in spain tips", 2800, 24, 0.6, "Informational"),
    ("spain driving laws", 3600, 26, 0.5, "Informational"),
    ("best time to rent a car in spain", 1800, 22, 0.7, "Informational"),
    ("car hire hidden charges", 4200, 30, 1.1, "Informational"),
    # Location city (not airport)
    ("car hire malaga city", 4800, 50, 2.6, "Transactional"),
    ("car hire alicante city centre", 2200, 44, 2.3, "Transactional"),
    ("car hire granada", 3400, 46, 2.4, "Transactional"),
    ("car hire seville", 4600, 52, 2.7, "Transactional"),
    ("car hire madrid", 8200, 68, 3.6, "Transactional"),
    ("car hire costa del sol", 3800, 48, 2.5, "Transactional"),
    ("car hire marbella", 2600, 42, 2.3, "Transactional"),
]

PAGES = [
    "/car-hire-malaga-airport/",
    "/car-hire-alicante-airport/",
    "/car-hire-tenerife/",
    "/car-hire-faro-airport/",
    "/car-hire-barcelona/",
    "/car-hire-rhodes/",
    "/car-hire-heraklion/",
    "/car-hire-lisbon/",
    "/car-hire-palma-mallorca/",
    "/car-hire-gran-canaria/",
    "/car-hire-lanzarote/",
    "/car-hire/spain/",
    "/car-hire/portugal/",
    "/car-hire/greece/",
    "/suv-hire/",
    "/electric-car-hire/",
    "/cheap-car-hire/",
    "/under-25-car-hire/",
    "/one-way-car-hire/",
    "/long-term-car-hire/",
    "/blog/car-hire-tips-spain/",
    "/blog/driving-in-spain/",
    "/faq/",
]

REVIEW_SAMPLES = [
    (5, "Excellent service at Malaga airport. Car was clean, pickup was fast and the price was much cheaper than the big brands. Will use Blue Car Rental every time I visit Spain."),
    (5, "Booked an SUV for a family holiday in Alicante. Great value, no hidden charges unlike other companies, and the staff were incredibly helpful when we had a question about the fuel policy."),
    (4, "Good experience overall. Car was exactly as described. Slight wait at the desk but they sorted it quickly. Would recommend for anyone needing a hire car in Tenerife."),
    (5, "Third time using Blue Car Rental. Always reliable, always cheap. The free cancellation policy is a massive plus — our flights changed and they were completely flexible."),
    (3, "Car was fine but the excess deposit was higher than expected. Would be helpful to make this clearer on the booking page. Otherwise no complaints."),
    (5, "Amazing! Got an electric car for a week in Lisbon. Was worried about charging infrastructure but the team gave brilliant advice on where to charge. Saved a fortune on fuel."),
    (4, "Picked up at Barcelona airport. Process was smooth and quick. Only reason for 4 stars is the car park is a bit of a walk from arrivals — signage could be better."),
    (5, "As an under-25 driver I always struggle to find affordable car hire. Blue Car Rental were the most competitive by a long way and didn't add crazy young driver surcharges."),
    (5, "Hired a 7-seater for the family in Rhodes. Perfect condition, great price. The team even helped us fit all the luggage in. Couldn't ask for more."),
    (2, "Disappointed by the lack of baby seat availability. We booked one online and it wasn't ready on arrival. Had to wait 45 minutes. Needs improvement."),
    (5, "One-way hire from Malaga to Madrid — absolutely seamless. No extra fees, no fuss. The car was comfortable and the handover in Madrid was just as easy as pickup."),
    (4, "Used for a corporate trip, very professional. Would love a loyalty scheme or business account option though — we hire cars very regularly across Europe."),
    (5, "Booked last minute for Faro airport and got an incredible deal. Car was spotless. I always compare car hire sites and these guys consistently come out cheapest."),
    (3, "The fuel policy was a bit confusing — full to full but the gauge was slightly below full when we collected. Minor issue but worth double-checking at collection."),
    (5, "Dubrovnik in peak summer — prices everywhere were insane except here. Genuinely good value, proper car (not some tiny tin can), and lovely staff."),
    (5, "Perfect for our Greek island road trip. Collected in Heraklion, dropped in Chania. No issues whatsoever. The car handled the mountain roads brilliantly."),
    (4, "Do you offer electric cars at Ibiza airport? That's the only thing that would make this a perfect 5. Everything else was flawless."),
    (5, "Website is easy to use, price was transparent, car was great. This is how car hire should be. No nasty surprises at the desk."),
    (3, "Waited nearly an hour at the Lanzarote desk. Seems understaffed in peak season. Car itself was fine."),
    (5, "Converted from using a big brand after seeing the price difference. Never going back. Blue Car Rental is now my first stop for every holiday."),
]

COMPETITORS = ["rentalcars.com", "sixt.co.uk", "europcar.co.uk", "hertz.co.uk"]


def _random_position(base: float, date_offset: int) -> float:
    """Generate a realistic position with slight trend and noise."""
    trend = date_offset * random.uniform(-0.05, 0.02)
    noise = random.gauss(0, 0.8)
    return max(1.0, min(100.0, base + trend + noise))


def _seasonal_multiplier(date: datetime, keyword: str) -> float:
    """Apply seasonal demand to impressions."""
    month = date.month
    if any(loc in keyword for loc in ["tenerife", "gran canaria", "lanzarote", "canaria"]):
        return {1: 1.4, 2: 1.3, 3: 1.1, 4: 0.9, 5: 0.9, 6: 0.9,
                7: 0.9, 8: 0.9, 9: 1.0, 10: 1.1, 11: 1.3, 12: 1.4}.get(month, 1.0)
    # Mediterranean summer peak
    return {1: 0.4, 2: 0.5, 3: 0.7, 4: 0.9, 5: 1.2, 6: 1.5,
            7: 1.8, 8: 1.9, 9: 1.4, 10: 0.9, 11: 0.5, 12: 0.4}.get(month, 1.0)


def seed_gsc(days: int = 90):
    print("Seeding GSC data...")
    records = []
    today = datetime.now()

    # Assign each keyword a base position (our rankings)
    kw_positions = {kw[0]: random.uniform(1.5, 25.0) for kw in SEED_KEYWORDS}

    for day_offset in range(days):
        date = (today - timedelta(days=day_offset)).strftime("%Y-%m-%d")
        dt = today - timedelta(days=day_offset)

        for kw, volume, difficulty, cpc, intent in SEED_KEYWORDS:
            base_pos = kw_positions[kw]
            position = _random_position(base_pos, day_offset)
            seasonal = _seasonal_multiplier(dt, kw)

            daily_vol = volume / 30
            ctr = max(0.01, 0.32 * math.exp(-0.15 * (position - 1)) + random.gauss(0, 0.02))
            impressions = int(daily_vol * seasonal * random.uniform(0.8, 1.2))
            clicks = int(impressions * ctr)

            # Assign most-relevant page
            page = PAGES[0]
            for pg in PAGES:
                loc = pg.replace("/car-hire-", "").replace("/", "").replace("-", " ").split()[0] if "/car-hire-" in pg else ""
                if loc and loc in kw:
                    page = pg
                    break

            records.append((date, kw, page, "gbr", "desktop", clicks, impressions, ctr, position))

    with db() as conn:
        conn.executemany(
            """INSERT OR REPLACE INTO gsc_queries
               (date, query, page, country, device, clicks, impressions, ctr, position)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            records,
        )
    print(f"  ✅ {len(records):,} GSC rows")


def seed_ga4(days: int = 90):
    print("Seeding GA4 data...")
    records = []
    today = datetime.now()

    page_metrics = {
        "/car-hire-malaga-airport/": (480, 0.045, 280),
        "/car-hire-alicante-airport/": (320, 0.042, 190),
        "/car-hire-tenerife/": (280, 0.038, 165),
        "/car-hire-palma-mallorca/": (240, 0.040, 145),
        "/car-hire-barcelona/": (210, 0.035, 120),
        "/car-hire-faro-airport/": (190, 0.041, 115),
        "/car-hire/spain/": (380, 0.028, 185),
        "/car-hire/portugal/": (160, 0.032, 95),
        "/car-hire/greece/": (220, 0.036, 140),
        "/cheap-car-hire/": (290, 0.031, 155),
        "/under-25-car-hire/": (120, 0.048, 80),
        "/electric-car-hire/": (90, 0.025, 40),
        "/one-way-car-hire/": (140, 0.039, 85),
        "/faq/": (180, 0.012, 30),
        "/blog/car-hire-tips-spain/": (95, 0.008, 12),
        "/blog/driving-in-spain/": (110, 0.006, 10),
    }

    for day_offset in range(days):
        date = (today - timedelta(days=day_offset)).strftime("%Y-%m-%d")
        dt = today - timedelta(days=day_offset)
        seasonal = _seasonal_multiplier(dt, "malaga")

        for page, (base_sessions, conv_rate, avg_rev_per_day) in page_metrics.items():
            sessions = int(base_sessions * seasonal * random.uniform(0.7, 1.3) / 30)
            sessions = max(1, sessions)
            conversions = int(sessions * conv_rate * random.uniform(0.8, 1.2))
            revenue = conversions * random.uniform(120, 280)

            records.append((date, page, sessions, int(sessions * 0.65), conversions,
                           revenue, random.uniform(0.3, 0.55), random.uniform(180, 360)))

    with db() as conn:
        conn.executemany(
            """INSERT OR REPLACE INTO ga4_pages
               (date, page_path, sessions, engaged_sessions, conversions, revenue,
                bounce_rate, avg_session_duration)
               VALUES (?,?,?,?,?,?,?,?)""",
            records,
        )
    print(f"  ✅ {len(records):,} GA4 rows")


def seed_semrush():
    print("Seeding Semrush data...")
    records = []
    for kw, volume, difficulty, cpc, intent in SEED_KEYWORDS:
        our_pos = random.randint(1, 28)
        our_url = PAGES[hash(kw) % len(PAGES)]
        records.append((kw, "uk", volume, difficulty, cpc, random.uniform(0.2, 0.9),
                        intent, our_pos, our_url, cfg.DOMAIN, None))

        for comp in COMPETITORS:
            comp_pos = random.randint(1, 15) if random.random() > 0.3 else None
            records.append((kw, "uk", volume, difficulty, cpc, random.uniform(0.2, 0.9),
                           intent, our_pos, our_url, comp, comp_pos))

    with db() as conn:
        conn.executemany(
            """INSERT OR REPLACE INTO semrush_keywords
               (keyword, database, volume, difficulty, cpc, competition,
                intent, our_position, our_url, competitor, competitor_position)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            records,
        )
    print(f"  ✅ {len(records):,} Semrush rows")


def seed_opportunities():
    print("Seeding opportunity scores...")
    records = []
    for kw, volume, difficulty, cpc, intent in SEED_KEYWORDS:
        our_pos = random.uniform(1.5, 25.0)
        comp_gap = 1.0 - (difficulty / 100)
        intent_score = {"Transactional": 1.0, "Commercial": 0.8, "Informational": 0.3}.get(intent, 0.5)
        rank_gap = min(1.0, math.log(our_pos, 20)) if our_pos > 1 else 0
        conv_rate = 0.035
        avg_rev = 185
        uplift = volume * 0.28 * conv_rate * avg_rev - volume * (0.32 * math.exp(-0.15 * (our_pos - 1))) * conv_rate * avg_rev
        uplift = max(0, uplift)
        score = round(min(100, (rank_gap * 30 + comp_gap * 25 + intent_score * 25 + min(1, math.log1p(uplift) / 10) * 20)), 1)
        page = PAGES[hash(kw) % len(PAGES)]

        rec_map = {
            "Transactional": f"Optimise title tag to include '{kw}'. Add FAQ schema with top 3 customer questions. Build 3 internal links from high-traffic pages. Target featured snippet for location query.",
            "Commercial": f"Create comparison-focused content for '{kw}'. Add review schema to surface star ratings. Target 'best' and 'cheapest' modifiers in H2s.",
            "Informational": f"Expand '{kw}' page to 1,200+ words. Add structured FAQ section. Link internally to relevant booking pages with commercial anchor text.",
        }

        records.append((
            kw, page, score,
            round(volume * 0.28 * conv_rate * avg_rev, 2),
            round(rank_gap, 3), round(comp_gap, 3),
            round(intent_score, 3), round(random.uniform(0.1, 0.4), 3),
            round(our_pos, 1), volume, difficulty,
            round(uplift, 2),
            rec_map.get(intent, "Review and optimise this page."),
        ))

    with db() as conn:
        conn.executemany(
            """INSERT OR REPLACE INTO opportunities
               (keyword, page, opp_score, revenue_potential, ranking_gap_score,
                competition_gap, intent_score, effort_penalty, current_position,
                search_volume, keyword_difficulty, estimated_rev_uplift, recommendation)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            records,
        )
    print(f"  ✅ {len(records)} opportunity scores")


def seed_reviews():
    print("Seeding reviews...")
    records = []
    sources = ["google"] * 14 + ["trustpilot"] * 6

    for i, (rating, body) in enumerate(REVIEW_SAMPLES):
        source = sources[i % len(sources)]
        sentiment = (rating - 3) / 2
        date = (datetime.now() - timedelta(days=random.randint(1, 365))).strftime("%Y-%m-%d")
        records.append((
            source, f"demo_{i}", rating, None, body,
            f"Customer {i+1}", None, date, "en", sentiment, 1,
        ))

    with db() as conn:
        conn.executemany(
            """INSERT OR IGNORE INTO reviews
               (source, review_id, rating, title, body, author,
                location, date, language, sentiment_score, processed)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            records,
        )
    print(f"  ✅ {len(records)} reviews")


def seed_review_insights():
    print("Seeding review insights...")
    insights = [
        ("keyword", "car hire malaga airport", 42, 0.7),
        ("keyword", "cheap car hire spain", 38, 0.6),
        ("keyword", "car hire no hidden charges", 31, 0.8),
        ("keyword", "electric car hire spain", 18, 0.9),
        ("keyword", "under 25 car hire", 24, 0.7),
        ("keyword", "one way car rental", 19, 0.6),
        ("keyword", "car hire excess insurance", 28, 0.4),
        ("keyword", "7 seater car hire", 22, 0.7),
        ("question", "Is there a baby seat available?", 18, 0.2),
        ("question", "Can I return to a different location?", 15, 0.5),
        ("question", "What is the fuel policy?", 34, 0.3),
        ("question", "Is there a young driver surcharge?", 22, 0.4),
        ("question", "Can I pay at the desk instead of online?", 12, 0.5),
        ("question", "Do you offer electric vehicles at all airports?", 16, 0.6),
        ("question", "Is there a loyalty programme?", 9, 0.6),
        ("question", "What documents do I need to collect the car?", 28, 0.4),
        ("pain_point", "Long wait at pickup desk in peak season", 24, -0.6),
        ("pain_point", "Excess deposit higher than expected", 19, -0.5),
        ("pain_point", "Baby seat not ready on arrival", 12, -0.7),
        ("pain_point", "Fuel gauge slightly below full at collection", 16, -0.4),
        ("pain_point", "Car park signage unclear at airport", 14, -0.4),
        ("pain_point", "Fuel policy confusing on website", 22, -0.5),
        ("topic", "Airport pickup experience", 52, 0.4),
        ("topic", "Pricing transparency", 48, 0.5),
        ("topic", "Vehicle condition", 38, 0.6),
        ("topic", "Staff helpfulness", 42, 0.7),
        ("topic", "Electric vehicles", 24, 0.8),
        ("topic", "Young driver policy", 18, 0.5),
        ("topic", "Baby / child seats", 16, 0.3),
        ("topic", "Fuel policy", 34, 0.2),
    ]

    with db() as conn:
        conn.executemany(
            """INSERT OR REPLACE INTO review_insights
               (insight_type, value, frequency, avg_sentiment)
               VALUES (?,?,?,?)""",
            insights,
        )
    print(f"  ✅ {len(insights)} review insights")


def seed_crawl_issues():
    print("Seeding crawl issues...")
    issues = [
        ("/car-hire-heraklion/", "Thin content", "medium", 200, 245),
        ("/car-hire-rhodes/", "Missing meta description", "medium", 200, 820),
        ("/car-hire-lanzarote/", "Thin content", "medium", 200, 312),
        ("/car-hire-ibiza-airport/", "Missing title", "high", 200, 0),
        ("/car-hire-split/", "404 response code", "critical", 404, 180),
        ("/car-hire-dubrovnik-airport/", "Thin content", "medium", 200, 280),
        ("/blog/car-hire-europe/", "Duplicate title", "high", 200, 95),
        ("/electric-car-hire/", "Missing meta description", "medium", 200, 640),
        ("/car-hire-malaga-city/", "Missing H1", "medium", 200, 720),
        ("/suv-hire-spain/", "Thin content", "medium", 200, 380),
        ("/van-hire/", "Missing canonical", "low", 200, 210),
        ("/car-hire-seville/", "Thin content", "medium", 200, 290),
        ("/car-hire-granada/", "Missing meta description", "medium", 200, 415),
        ("/corporate-car-hire/", "Thin content", "medium", 200, 520),
        ("/car-hire-malta-airport/", "Non-indexable", "high", 200, 390),
    ]

    today = datetime.now().strftime("%Y-%m-%d")
    with db() as conn:
        conn.executemany(
            """INSERT OR REPLACE INTO crawl_issues
               (crawl_date, url, issue_type, severity, http_status, word_count, traffic_impact)
               VALUES (?,?,?,?,?,?,?)""",
            [(today, url, issue, severity, status, words, random.randint(20, 500))
             for url, issue, severity, status, words in issues],
        )
    print(f"  ✅ {len(issues)} crawl issues")


def seed_gbp():
    print("Seeding GBP metrics...")
    records = []
    today = datetime.now()
    for day_offset in range(30):
        date = (today - timedelta(days=day_offset)).strftime("%Y-%m-%d")
        seasonal = 1.0 + 0.3 * math.sin(day_offset / 30 * math.pi)
        records.append((
            date, "primary", "Blue Car Rental",
            int(2800 * seasonal * random.uniform(0.85, 1.15)),
            int(1900 * seasonal * random.uniform(0.85, 1.15)),
            int(380 * seasonal * random.uniform(0.85, 1.15)),
            int(120 * seasonal * random.uniform(0.85, 1.15)),
            int(95 * seasonal * random.uniform(0.85, 1.15)),
            4.6, 5000 + day_offset * 3,
        ))

    with db() as conn:
        conn.executemany(
            """INSERT OR REPLACE INTO gbp_metrics
               (date, location_id, location_name, views_search, views_maps,
                clicks_website, clicks_call, clicks_driving, avg_rating, review_count)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            records,
        )
    print(f"  ✅ {len(records)} GBP metric rows")


def seed_alerts():
    print("Seeding alerts...")
    alerts = [
        ("pre_drop", "warning", "⚠️ Pre-drop signal: 'car hire malaga airport'",
         "Position worsening (4.2 → 5.8) | CTR dropping while impressions stable", "car hire malaga airport"),
        ("traffic_drop", "high", "📉 Traffic drop: /car-hire-heraklion/",
         "Sessions dropped 22% vs prior 2 weeks", "/car-hire-heraklion/"),
        ("competitor_new_pages", "warning", "🕵️ sixt.co.uk: 8 new pages detected",
         "New pages may target your keywords. Review in Competitor Intelligence.", "sixt.co.uk"),
        ("crawl_spike", "high", "🕷️ Crawl issue spike: +12 new issues",
         "Previous: 8, Current: 20", None),
    ]

    with db() as conn:
        conn.executemany(
            """INSERT INTO alerts (alert_type, severity, title, detail, entity)
               VALUES (?,?,?,?,?)""",
            alerts,
        )
    print(f"  ✅ {len(alerts)} alerts")


def seed_ranking_history():
    print("Seeding ranking history...")
    records = []
    today = datetime.now()
    tracked = SEED_KEYWORDS[:15]
    kw_base = {kw[0]: random.uniform(2, 18) for kw in tracked}

    for day_offset in range(180):
        date = (today - timedelta(days=day_offset)).strftime("%Y-%m-%d")
        for kw, *_ in tracked:
            pos = _random_position(kw_base[kw], day_offset)
            records.append((date, kw, round(pos, 1), PAGES[hash(kw) % len(PAGES)]))

    with db() as conn:
        conn.executemany(
            "INSERT OR REPLACE INTO ranking_history(date, keyword, position, page) VALUES (?,?,?,?)",
            records,
        )
    print(f"  ✅ {len(records):,} ranking history rows")


def seed_competitor_pages():
    print("Seeding competitor pages...")
    comp_pages = [
        ("sixt.co.uk", "https://www.sixt.co.uk/car-rental/spain/malaga/malaga-airport/", "Car Rental Malaga Airport | SIXT", 1240, 1),
        ("sixt.co.uk", "https://www.sixt.co.uk/car-rental/spain/alicante/alicante-airport/", "Car Rental Alicante Airport | SIXT", 980, 1),
        ("europcar.co.uk", "https://www.europcar.co.uk/location/spain/malaga/malaga-airport", "Car Hire Malaga Airport | Europcar", 1480, 0),
        ("hertz.co.uk", "https://www.hertz.co.uk/rentacar/reservation/car-rental-malaga", "Car Hire Malaga | Hertz", 1820, 0),
        ("sixt.co.uk", "https://www.sixt.co.uk/electric-cars/", "Electric Car Rental UK & Europe | SIXT", 2100, 1),
        ("rentalcars.com", "https://www.rentalcars.com/en/country/es/", "Car Hire Spain | Rentalcars.com", 3200, 0),
    ]

    with db() as conn:
        conn.executemany(
            """INSERT OR IGNORE INTO competitor_pages
               (competitor, url, title, word_count, is_new, first_seen, threat_score)
               VALUES (?,?,?,?,?,datetime('now'),0.7)""",
            comp_pages,
        )
    print(f"  ✅ {len(comp_pages)} competitor pages")


def seed_pull_log():
    with db() as conn:
        conn.executemany(
            """INSERT INTO pull_log(source, status, rows_pulled, started_at)
               VALUES (?,?,?,datetime('now', ?))""",
            [
                ("gsc", "success", 8420, "-2 hours"),
                ("ga4", "success", 1640, "-2 hours"),
                ("semrush_domain", "success", len(SEED_KEYWORDS), "-1 hour 50 minutes"),
                ("google_reviews", "success", 14, "-1 hour 40 minutes"),
                ("trustpilot_reviews", "success", 6, "-1 hour 39 minutes"),
            ],
        )


def main():
    print("\n🧠 SEO Brain — Demo Data Seeder")
    print("=" * 50)
    print(f"Database: {cfg.DATABASE_PATH}\n")

    init_db()
    seed_gsc()
    seed_ga4()
    seed_semrush()
    seed_opportunities()
    seed_reviews()
    seed_review_insights()
    seed_crawl_issues()
    seed_gbp()
    seed_alerts()
    seed_ranking_history()
    seed_competitor_pages()
    seed_pull_log()

    print("\n" + "=" * 50)
    print("✅ Demo data seeded successfully!")
    print("\nNext step:")
    print("  python main.py dashboard")
    print("  → Opens at http://localhost:8501\n")


if __name__ == "__main__":
    main()
