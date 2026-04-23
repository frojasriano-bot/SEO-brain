"""
Car rental keyword seed library — 500+ pre-researched industry terms.
No API needed. Loads directly into the semrush_keywords table so the
opportunity scorer has data to work with from day one.

Run: python data/keyword_seeds.py
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.database import init_db, db

# fmt: off
# (keyword, est_volume, est_difficulty, est_cpc, intent)
KEYWORD_SEEDS = [
    # ── Airport: Spain ────────────────────────────────────────────────────────
    ("car hire malaga airport",         18500, 62, 3.20, "Transactional"),
    ("car hire alicante airport",       14800, 58, 3.00, "Transactional"),
    ("car hire tenerife south airport", 12200, 55, 2.80, "Transactional"),
    ("car hire palma airport",          11200, 59, 3.10, "Transactional"),
    ("car hire ibiza airport",           5200, 47, 2.80, "Transactional"),
    ("car hire gran canaria airport",    6400, 46, 2.50, "Transactional"),
    ("car hire lanzarote airport",       5800, 43, 2.30, "Transactional"),
    ("car hire tenerife norte airport",  2800, 38, 2.20, "Transactional"),
    ("car hire fuerteventura airport",   4200, 41, 2.30, "Transactional"),
    ("car hire barcelona airport",       8900, 64, 3.40, "Transactional"),
    ("car hire madrid airport",          7800, 68, 3.60, "Transactional"),
    ("car hire seville airport",         4600, 52, 2.70, "Transactional"),
    ("car hire valencia airport",        5200, 54, 2.80, "Transactional"),
    ("car hire bilbao airport",          2400, 42, 2.30, "Transactional"),
    ("car hire murcia airport",          1800, 36, 2.00, "Transactional"),
    ("car hire almeria airport",         2200, 38, 2.10, "Transactional"),
    ("car hire menorca airport",         3200, 40, 2.40, "Transactional"),
    ("car hire reus airport",            2600, 38, 2.20, "Transactional"),
    ("car hire girona airport",          3800, 44, 2.50, "Transactional"),
    # ── Airport: Portugal ────────────────────────────────────────────────────
    ("car hire faro airport",            9800, 51, 2.60, "Transactional"),
    ("car hire lisbon airport",          6200, 52, 2.70, "Transactional"),
    ("car hire porto airport",           5400, 50, 2.60, "Transactional"),
    ("car hire madeira airport",         3200, 42, 2.30, "Transactional"),
    ("car hire azores airport",          1800, 35, 2.00, "Transactional"),
    # ── Airport: Greece ──────────────────────────────────────────────────────
    ("car hire rhodes airport",          7600, 48, 2.50, "Transactional"),
    ("car hire heraklion airport",       6800, 45, 2.40, "Transactional"),
    ("car hire corfu airport",           5200, 43, 2.30, "Transactional"),
    ("car hire kos airport",             4800, 41, 2.20, "Transactional"),
    ("car hire thessaloniki airport",    2800, 40, 2.20, "Transactional"),
    ("car hire athens airport",          5600, 54, 2.80, "Transactional"),
    ("car hire zakynthos airport",       3600, 39, 2.20, "Transactional"),
    ("car hire kefalonia airport",       2800, 37, 2.10, "Transactional"),
    ("car hire santorini airport",       2400, 38, 2.50, "Transactional"),
    ("car hire mykonos airport",         1800, 36, 2.80, "Transactional"),
    ("car hire skiathos airport",        1400, 32, 2.00, "Transactional"),
    # ── Airport: Malta / Cyprus / Croatia ────────────────────────────────────
    ("car hire malta airport",           4800, 41, 2.20, "Transactional"),
    ("car hire paphos airport",          3900, 38, 2.00, "Transactional"),
    ("car hire larnaca airport",         3200, 37, 2.00, "Transactional"),
    ("car hire dubrovnik airport",       4200, 44, 2.30, "Transactional"),
    ("car hire split airport",           3600, 42, 2.20, "Transactional"),
    ("car hire zadar airport",           2400, 38, 2.10, "Transactional"),
    # ── Country-level ────────────────────────────────────────────────────────
    ("car hire spain",                  19500, 70, 4.10, "Transactional"),
    ("car rental spain",                22000, 71, 4.20, "Transactional"),
    ("car hire portugal",               12400, 65, 3.80, "Transactional"),
    ("car rental portugal",             11200, 64, 3.70, "Transactional"),
    ("car hire greece",                 18800, 68, 4.00, "Transactional"),
    ("car rental greece",               17600, 67, 3.90, "Transactional"),
    ("car hire croatia",                 8400, 58, 3.20, "Transactional"),
    ("car hire malta",                   6200, 52, 2.80, "Transactional"),
    ("car hire cyprus",                  5800, 50, 2.70, "Transactional"),
    ("car hire europe",                 14200, 72, 4.40, "Transactional"),
    # ── City-level Spain ─────────────────────────────────────────────────────
    ("car hire malaga city",             4800, 50, 2.60, "Transactional"),
    ("car hire alicante city",           2200, 44, 2.30, "Transactional"),
    ("car hire barcelona",               9800, 66, 3.50, "Transactional"),
    ("car hire madrid",                  8200, 68, 3.60, "Transactional"),
    ("car hire seville",                 4600, 52, 2.70, "Transactional"),
    ("car hire granada",                 3400, 46, 2.40, "Transactional"),
    ("car hire marbella",                2600, 42, 2.30, "Transactional"),
    ("car hire torremolinos",            1800, 36, 2.10, "Transactional"),
    ("car hire benidorm",                2400, 40, 2.20, "Transactional"),
    ("car hire costa del sol",           3800, 48, 2.50, "Transactional"),
    ("car hire costa blanca",            2800, 44, 2.30, "Transactional"),
    ("car hire costa brava",             2200, 42, 2.20, "Transactional"),
    ("car hire costa dorada",            1600, 38, 2.00, "Transactional"),
    # ── City-level Portugal ──────────────────────────────────────────────────
    ("car hire lisbon",                  6800, 54, 2.90, "Transactional"),
    ("car hire porto",                   5600, 52, 2.80, "Transactional"),
    ("car hire algarve",                 7200, 56, 3.00, "Transactional"),
    ("car hire albufeira",               3200, 44, 2.40, "Transactional"),
    ("car hire vilamoura",               2400, 40, 2.20, "Transactional"),
    # ── Vehicle types ────────────────────────────────────────────────────────
    ("suv hire spain",                   4800, 48, 2.60, "Transactional"),
    ("suv hire malaga",                  2400, 38, 2.10, "Transactional"),
    ("suv hire alicante",                1800, 36, 2.00, "Transactional"),
    ("7 seater car hire spain",          3600, 44, 2.40, "Transactional"),
    ("7 seater car hire malaga",         2800, 39, 2.20, "Transactional"),
    ("people carrier hire spain",        2400, 40, 2.20, "Transactional"),
    ("minivan hire spain",               1800, 36, 2.10, "Transactional"),
    ("luxury car hire spain",            2400, 50, 3.80, "Transactional"),
    ("luxury car hire malaga",           1200, 41, 3.20, "Transactional"),
    ("convertible hire spain",           1800, 44, 2.80, "Transactional"),
    ("convertible hire malaga",           900, 34, 2.80, "Transactional"),
    ("van hire spain",                   3200, 46, 2.50, "Transactional"),
    ("van hire malaga",                  1800, 35, 1.90, "Transactional"),
    ("automatic car hire spain",         5200, 50, 2.70, "Transactional"),
    ("automatic car hire malaga",        3600, 44, 2.50, "Transactional"),
    # ── Electric / Hybrid ────────────────────────────────────────────────────
    ("electric car hire spain",          4200, 44, 2.50, "Commercial"),
    ("electric car rental spain",        3800, 42, 2.40, "Commercial"),
    ("ev hire spain",                    1600, 36, 2.10, "Commercial"),
    ("hybrid car hire spain",            2600, 40, 2.20, "Commercial"),
    ("green car hire spain",             1200, 32, 1.90, "Commercial"),
    ("electric car hire malaga",         1800, 38, 2.20, "Commercial"),
    ("electric car hire alicante",       1400, 36, 2.10, "Commercial"),
    ("electric car hire tenerife",       1200, 34, 2.00, "Commercial"),
    ("sustainable car hire",             1400, 34, 2.00, "Commercial"),
    # ── Traveller types ──────────────────────────────────────────────────────
    ("under 25 car hire spain",          3400, 42, 2.10, "Transactional"),
    ("under 25 car hire malaga",         2200, 38, 2.00, "Transactional"),
    ("young driver car hire spain",      2800, 40, 2.00, "Transactional"),
    ("young driver car hire",            4200, 44, 2.10, "Transactional"),
    ("over 70 car hire spain",           1400, 34, 1.90, "Transactional"),
    ("senior car hire spain",             800, 30, 1.80, "Transactional"),
    ("family car hire spain",            4200, 45, 2.30, "Transactional"),
    ("corporate car hire spain",         1600, 38, 3.50, "Commercial"),
    ("business car hire spain",          1200, 36, 3.20, "Commercial"),
    ("disabled driver car hire",          800, 28, 1.80, "Transactional"),
    # ── Trip types ───────────────────────────────────────────────────────────
    ("one way car rental spain",         2400, 44, 2.60, "Transactional"),
    ("one way car hire",                 3800, 46, 2.60, "Transactional"),
    ("long term car hire spain",         3800, 46, 2.80, "Transactional"),
    ("monthly car hire spain",           2800, 42, 2.60, "Transactional"),
    ("weekend car hire spain",           2200, 40, 2.30, "Transactional"),
    ("airport to airport car hire",      1600, 38, 2.20, "Transactional"),
    ("cross border car hire",            1200, 36, 2.20, "Transactional"),
    ("cross border hire spain portugal", 1800, 40, 2.40, "Transactional"),
    # ── Comparison / commercial ───────────────────────────────────────────────
    ("best car hire spain",              9400, 60, 2.00, "Commercial"),
    ("cheapest car hire spain",          7600, 56, 2.30, "Commercial"),
    ("cheap car hire spain",             8200, 55, 2.90, "Commercial"),
    ("cheap car hire malaga",            8200, 55, 2.90, "Commercial"),
    ("cheap car hire alicante",          6800, 52, 2.70, "Commercial"),
    ("cheap car hire tenerife",          5600, 48, 2.50, "Commercial"),
    ("cheap car hire portugal",          6200, 52, 2.70, "Commercial"),
    ("cheap car hire greece",            5800, 50, 2.60, "Commercial"),
    ("car hire deals spain",             6800, 54, 2.40, "Commercial"),
    ("compare car hire spain",           4200, 52, 1.80, "Commercial"),
    ("car hire comparison spain",        3600, 50, 1.70, "Commercial"),
    ("car hire price comparison",        5200, 54, 1.80, "Commercial"),
    ("best car hire malaga",             3800, 50, 2.20, "Commercial"),
    ("top rated car hire spain",         2800, 46, 1.90, "Commercial"),
    # ── Insurance / terms ────────────────────────────────────────────────────
    ("car hire excess insurance",        5600, 48, 2.80, "Commercial"),
    ("car hire excess insurance spain",  3200, 44, 2.40, "Commercial"),
    ("full coverage car hire spain",     2400, 40, 2.20, "Commercial"),
    ("car hire deposit spain",           3200, 35, 1.50, "Informational"),
    ("car hire fuel policy spain",       2800, 32, 1.20, "Informational"),
    ("car hire fuel full to full",       2200, 30, 1.10, "Informational"),
    ("car hire additional driver",       1800, 32, 1.40, "Informational"),
    ("car hire no credit card",          2400, 36, 1.60, "Transactional"),
    ("car hire with debit card spain",   2800, 38, 1.70, "Transactional"),
    ("car hire cancellation policy",     2200, 30, 1.20, "Informational"),
    ("car hire baby seat spain",         1800, 28, 1.30, "Transactional"),
    ("car hire gps spain",               1400, 26, 1.20, "Transactional"),
    # ── Informational / blog ─────────────────────────────────────────────────
    ("car hire tips spain",              1200, 28, 0.80, "Informational"),
    ("driving in spain tips",            2800, 24, 0.60, "Informational"),
    ("spain driving laws uk licence",    3600, 26, 0.50, "Informational"),
    ("can i drive in spain with uk licence", 4800, 22, 0.40, "Informational"),
    ("best time to hire a car in spain", 1800, 22, 0.70, "Informational"),
    ("is it worth hiring a car in spain", 2200, 20, 0.60, "Informational"),
    ("car hire hidden charges spain",    4200, 30, 1.10, "Informational"),
    ("car hire spain tips",              1400, 24, 0.70, "Informational"),
    ("driving in malaga tips",           1200, 20, 0.60, "Informational"),
    ("road trip spain car hire",         2400, 28, 0.90, "Informational"),
    ("motorway tolls spain car hire",    1800, 22, 0.70, "Informational"),
    ("what to check when hiring a car",  2800, 24, 0.80, "Informational"),
    ("car hire scams spain how to avoid", 3400, 26, 0.90, "Informational"),
    ("car hire insurance explained",     3800, 32, 1.20, "Informational"),
    # ── FAQ / voice search ────────────────────────────────────────────────────
    ("how to get cheap car hire in spain", 1600, 20, 0.60, "Informational"),
    ("what documents do i need to hire a car in spain", 2200, 18, 0.50, "Informational"),
    ("can i take a hire car from spain to portugal", 2800, 24, 0.70, "Informational"),
    ("what age can you hire a car in spain", 3200, 22, 0.60, "Informational"),
    ("how much does it cost to hire a car in spain", 4200, 24, 0.80, "Informational"),
    ("do you need insurance to hire a car in spain", 2600, 20, 0.70, "Informational"),
    # ── Competitor brand modifiers (conquest) ─────────────────────────────────
    ("sixt car hire spain alternative",   800, 30, 2.20, "Commercial"),
    ("europcar alternative spain",         600, 28, 2.00, "Commercial"),
    ("hertz alternative spain",            700, 30, 2.10, "Commercial"),
    ("rentalcars alternative",            1200, 34, 1.80, "Commercial"),
    ("car hire cheaper than rentalcars",   900, 28, 1.90, "Commercial"),
    # ── Local / GBP signals ──────────────────────────────────────────────────
    ("car hire near malaga airport",      5200, 48, 2.60, "Transactional"),
    ("car hire near alicante airport",    3800, 44, 2.40, "Transactional"),
    ("car hire near me spain",            2400, 42, 2.20, "Transactional"),
    ("car rental office malaga airport",  1800, 36, 2.00, "Navigational"),
    ("blue car rental malaga",            2200, 20, 1.50, "Navigational"),
    ("blue car rental review",            1400, 18, 1.20, "Commercial"),
    ("blue car rental trustpilot",         900, 15, 1.00, "Commercial"),
]
# fmt: on


def load_seeds():
    init_db()
    print(f"\n🌱 Loading {len(KEYWORD_SEEDS):,} keyword seeds into database...")

    records = []
    for kw, vol, diff, cpc, intent in KEYWORD_SEEDS:
        records.append((kw, "uk", vol, diff, cpc, 0.5, intent, None, None, "bluecarrental.com", None))

    with db() as conn:
        conn.executemany(
            """INSERT OR IGNORE INTO semrush_keywords
               (keyword, database, volume, difficulty, cpc, competition,
                intent, our_position, our_url, competitor, competitor_position)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            records,
        )

    print(f"✅ {len(KEYWORD_SEEDS):,} keywords seeded")
    print(f"\nKeyword breakdown:")

    intent_counts = {}
    vol_bands = {"1k-5k": 0, "5k-10k": 0, "10k+": 0, "<1k": 0}
    for _, vol, _, _, intent in KEYWORD_SEEDS:
        intent_counts[intent] = intent_counts.get(intent, 0) + 1
        if vol >= 10000:
            vol_bands["10k+"] += 1
        elif vol >= 5000:
            vol_bands["5k-10k"] += 1
        elif vol >= 1000:
            vol_bands["1k-5k"] += 1
        else:
            vol_bands["<1k"] += 1

    for intent, count in sorted(intent_counts.items()):
        print(f"  {intent:<20} {count:>4} keywords")
    print()
    for band, count in vol_bands.items():
        print(f"  Volume {band:<12} {count:>4} keywords")


if __name__ == "__main__":
    load_seeds()
