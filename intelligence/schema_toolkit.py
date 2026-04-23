"""
Schema Markup Toolkit — generates valid JSON-LD for every car rental page type.

Supported schemas:
  - LocalBusiness / CarRental (location pages)
  - FAQPage (FAQ sections)
  - BreadcrumbList (navigation)
  - AggregateRating (review stars in SERPs)
  - Product / Offer (vehicle type pages)
  - Article (blog posts)
  - WebSite + SiteLinksSearchBox (homepage)

Run standalone:  python intelligence/schema_toolkit.py
Or import:       from intelligence.schema_toolkit import generate_location_schema
"""
import json
import sys
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).parent.parent))
from core.config import cfg

BASE_URL = f"https://www.{cfg.DOMAIN}"
BRAND = cfg.BRAND_NAME


# ── Core generators ───────────────────────────────────────────────────────────

def generate_car_rental_schema(
    location_name: str,
    page_url: str,
    address_locality: str,
    address_country: str = "ES",
    lat: Optional[float] = None,
    lng: Optional[float] = None,
    phone: Optional[str] = None,
    avg_rating: float = 4.6,
    review_count: int = 5000,
    price_range: str = "££",
    opening_hours: Optional[list[str]] = None,
    image_url: Optional[str] = None,
) -> dict:
    """LocalBusiness + CarRental schema for location pages."""
    schema = {
        "@context": "https://schema.org",
        "@type": ["LocalBusiness", "CarRental"],
        "name": f"{BRAND} — {location_name}",
        "url": page_url,
        "telephone": phone or "",
        "priceRange": price_range,
        "currenciesAccepted": "GBP, EUR",
        "paymentAccepted": "Credit Card, Debit Card",
        "address": {
            "@type": "PostalAddress",
            "addressLocality": address_locality,
            "addressCountry": address_country,
        },
        "aggregateRating": {
            "@type": "AggregateRating",
            "ratingValue": str(avg_rating),
            "reviewCount": str(review_count),
            "bestRating": "5",
            "worstRating": "1",
        },
        "openingHoursSpecification": [
            {"@type": "OpeningHoursSpecification",
             "dayOfWeek": ["Monday","Tuesday","Wednesday","Thursday","Friday"],
             "opens": "08:00", "closes": "22:00"},
            {"@type": "OpeningHoursSpecification",
             "dayOfWeek": ["Saturday","Sunday"],
             "opens": "08:00", "closes": "20:00"},
        ],
        "parentOrganization": {
            "@type": "Organization",
            "name": BRAND,
            "url": BASE_URL,
        },
    }
    if lat and lng:
        schema["geo"] = {"@type": "GeoCoordinates", "latitude": lat, "longitude": lng}
    if image_url:
        schema["image"] = image_url
    if opening_hours:
        schema["openingHours"] = opening_hours
    return schema


def generate_faq_schema(faqs: list[dict]) -> dict:
    """
    FAQPage schema.
    faqs = [{"question": "...", "answer": "..."}, ...]
    """
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": faq["question"],
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": faq["answer"],
                },
            }
            for faq in faqs
        ],
    }


def generate_breadcrumb_schema(crumbs: list[tuple[str, str]]) -> dict:
    """
    BreadcrumbList schema.
    crumbs = [("Home", "https://..."), ("Car Hire Spain", "https://..."), ("Malaga", None)]
    """
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {
                "@type": "ListItem",
                "position": i + 1,
                "name": name,
                **({"item": url} if url else {}),
            }
            for i, (name, url) in enumerate(crumbs)
        ],
    }


def generate_aggregate_rating_schema(
    avg_rating: float = 4.6,
    review_count: int = 5000,
    best_rating: float = 5.0,
) -> dict:
    return {
        "@context": "https://schema.org",
        "@type": "Organization",
        "name": BRAND,
        "url": BASE_URL,
        "aggregateRating": {
            "@type": "AggregateRating",
            "ratingValue": str(round(avg_rating, 1)),
            "reviewCount": str(review_count),
            "bestRating": str(best_rating),
            "worstRating": "1",
        },
    }


def generate_vehicle_schema(
    vehicle_type: str,
    page_url: str,
    description: str,
    min_price: float,
    currency: str = "GBP",
    image_url: Optional[str] = None,
) -> dict:
    """Product schema for vehicle type pages (SUV hire, electric car hire, etc.)"""
    schema = {
        "@context": "https://schema.org",
        "@type": "Product",
        "name": vehicle_type,
        "description": description,
        "url": page_url,
        "brand": {"@type": "Brand", "name": BRAND},
        "offers": {
            "@type": "AggregateOffer",
            "lowPrice": str(min_price),
            "priceCurrency": currency,
            "availability": "https://schema.org/InStock",
            "url": page_url,
        },
        "aggregateRating": {
            "@type": "AggregateRating",
            "ratingValue": "4.6",
            "reviewCount": "5000",
        },
    }
    if image_url:
        schema["image"] = image_url
    return schema


def generate_article_schema(
    title: str,
    page_url: str,
    date_published: str,
    date_modified: str,
    author: str = f"{cfg.BRAND_NAME} SEO Team",
    description: Optional[str] = None,
    image_url: Optional[str] = None,
) -> dict:
    schema = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": title,
        "url": page_url,
        "datePublished": date_published,
        "dateModified": date_modified,
        "author": {"@type": "Organization", "name": author},
        "publisher": {
            "@type": "Organization",
            "name": BRAND,
            "url": BASE_URL,
        },
    }
    if description:
        schema["description"] = description
    if image_url:
        schema["image"] = {"@type": "ImageObject", "url": image_url}
    return schema


def generate_website_schema() -> dict:
    """Homepage WebSite + SiteLinksSearchBox schema."""
    return {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": BRAND,
        "url": BASE_URL,
        "potentialAction": {
            "@type": "SearchAction",
            "target": {
                "@type": "EntryPoint",
                "urlTemplate": f"{BASE_URL}/search?q={{search_term_string}}",
            },
            "query-input": "required name=search_term_string",
        },
    }


def generate_review_schema(
    review_text: str,
    author: str,
    rating: int,
    date: str,
) -> dict:
    return {
        "@context": "https://schema.org",
        "@type": "Review",
        "reviewBody": review_text,
        "author": {"@type": "Person", "name": author},
        "reviewRating": {
            "@type": "Rating",
            "ratingValue": str(rating),
            "bestRating": "5",
        },
        "datePublished": date,
        "itemReviewed": {
            "@type": "LocalBusiness",
            "name": BRAND,
        },
    }


def to_script_tag(schema: dict) -> str:
    """Wrap schema dict in a <script> tag ready to paste into HTML."""
    return f'<script type="application/ld+json">\n{json.dumps(schema, indent=2)}\n</script>'


def combine_schemas(*schemas: dict) -> str:
    """Combine multiple schemas into one script tag using @graph."""
    combined = {
        "@context": "https://schema.org",
        "@graph": [
            {k: v for k, v in s.items() if k != "@context"}
            for s in schemas
        ],
    }
    return f'<script type="application/ld+json">\n{json.dumps(combined, indent=2)}\n</script>'


# ── Pre-built location schemas ────────────────────────────────────────────────

LOCATION_CONFIGS = {
    "malaga-airport": {
        "name": "Malaga Airport",
        "locality": "Málaga",
        "country": "ES",
        "lat": 36.6749,
        "lng": -4.4991,
        "url": f"{BASE_URL}/car-hire-malaga-airport/",
        "faqs": [
            {"question": "Where do I collect my hire car at Malaga Airport?",
             "answer": "Collect your hire car from the rental village at Malaga Airport (AGP), a short shuttle bus ride from the terminal. Follow the car hire signs after baggage reclaim. Our desk is clearly marked."},
            {"question": "What documents do I need to collect my hire car at Malaga Airport?",
             "answer": "You'll need your full driving licence (UK or international), the booking confirmation, and a credit or debit card in the main driver's name for the security deposit."},
            {"question": "Is there a young driver surcharge at Malaga Airport?",
             "answer": "Drivers aged 21–24 can hire with us at Malaga Airport with no age surcharge. Drivers must be 21 or over and hold a full licence for at least 2 years."},
            {"question": "Can I hire an electric car at Malaga Airport?",
             "answer": "Yes, we offer electric vehicle hire at Malaga Airport. Charging infrastructure across Málaga and the Costa del Sol is excellent, and we'll advise on the best charging points for your trip."},
            {"question": "What is the fuel policy for car hire at Malaga Airport?",
             "answer": "We operate a full-to-full fuel policy. You'll collect the car with a full tank and return it full. This is the most transparent and cost-effective policy — no pre-purchase required."},
        ],
    },
    "alicante-airport": {
        "name": "Alicante Airport",
        "locality": "Alicante",
        "country": "ES",
        "lat": 38.2822,
        "lng": -0.5582,
        "url": f"{BASE_URL}/car-hire-alicante-airport/",
        "faqs": [
            {"question": "Where is the car hire desk at Alicante Airport?",
             "answer": "Car hire desks at Alicante-Elche Airport (ALC) are located in the arrivals hall on the ground floor. Our desk is in the main rental area alongside other providers."},
            {"question": "Can I take my hire car from Alicante to other regions of Spain?",
             "answer": "Yes, you can travel freely across mainland Spain with your hire car. Cross-border travel to Portugal, France, or other countries is available on request — just let us know at booking."},
            {"question": "What is the youngest age to hire a car at Alicante Airport?",
             "answer": "The minimum age to hire a car at Alicante Airport is 21. Drivers aged 21–24 may hire without any young driver surcharge."},
        ],
    },
    "tenerife-south": {
        "name": "Tenerife South Airport",
        "locality": "Tenerife",
        "country": "ES",
        "lat": 28.0445,
        "lng": -16.5725,
        "url": f"{BASE_URL}/car-hire-tenerife/",
        "faqs": [
            {"question": "Where do I pick up my hire car at Tenerife South Airport?",
             "answer": "Car hire is available from the rental village at Tenerife South Airport (TFS), accessed via a short shuttle from the terminal. Follow signs for 'Coches de alquiler' after arrivals."},
            {"question": "Is car hire available year-round at Tenerife South Airport?",
             "answer": "Yes, we operate year-round at Tenerife South. Tenerife enjoys warm weather in winter, making it one of our busiest destinations even in January and February."},
            {"question": "Can I hire an automatic car at Tenerife?",
             "answer": "Yes, automatic cars are available at Tenerife South Airport. We recommend booking in advance during peak season (June–September and December–January) to guarantee availability."},
        ],
    },
}


def generate_all_location_schemas() -> dict[str, str]:
    """Generate schema markup for all pre-configured locations."""
    results = {}
    for location_key, config in LOCATION_CONFIGS.items():
        car_rental = generate_car_rental_schema(
            location_name=config["name"],
            page_url=config["url"],
            address_locality=config["locality"],
            address_country=config["country"],
            lat=config.get("lat"),
            lng=config.get("lng"),
        )
        faq = generate_faq_schema(config["faqs"])
        breadcrumb = generate_breadcrumb_schema([
            ("Home", BASE_URL),
            ("Car Hire Spain", f"{BASE_URL}/car-hire/spain/"),
            (f"Car Hire {config['name']}", None),
        ])
        results[location_key] = combine_schemas(car_rental, faq, breadcrumb)
    return results


def export_schemas_to_file(output_dir: str = "exports/schemas"):
    """Export all location schemas to individual HTML snippet files."""
    from pathlib import Path
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    schemas = generate_all_location_schemas()
    for location, markup in schemas.items():
        (out / f"{location}_schema.html").write_text(markup, encoding="utf-8")
        print(f"  ✅ {location}_schema.html")

    # Homepage schema
    homepage = combine_schemas(
        generate_website_schema(),
        generate_aggregate_rating_schema(),
    )
    (out / "homepage_schema.html").write_text(homepage, encoding="utf-8")
    print(f"  ✅ homepage_schema.html")

    print(f"\n✅ {len(schemas) + 1} schema files exported to {output_dir}/")


if __name__ == "__main__":
    print(f"\n🔧 Schema Markup Toolkit — {BRAND}")
    print("=" * 50)

    schemas = generate_all_location_schemas()
    print(f"Generated schemas for {len(schemas)} locations:\n")
    for loc in schemas:
        print(f"  ✅ {loc}")

    print(f"\nSample — Malaga Airport (truncated):")
    print(schemas["malaga-airport"][:500] + "\n  ...\n")

    print("To export all schemas to files:")
    print("  from intelligence.schema_toolkit import export_schemas_to_file")
    print("  export_schemas_to_file('exports/schemas')")
