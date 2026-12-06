"""
Location classification helpers for filtering postings by country/region.
"""
from __future__ import annotations

import re

_US_STATE_NAMES = (
    "alabama",
    "alaska",
    "arizona",
    "arkansas",
    "california",
    "colorado",
    "connecticut",
    "delaware",
    "district of columbia",
    "florida",
    "georgia",
    "hawaii",
    "idaho",
    "illinois",
    "indiana",
    "iowa",
    "kansas",
    "kentucky",
    "louisiana",
    "maine",
    "maryland",
    "massachusetts",
    "michigan",
    "minnesota",
    "mississippi",
    "missouri",
    "montana",
    "nebraska",
    "nevada",
    "new hampshire",
    "new jersey",
    "new mexico",
    "new york",
    "north carolina",
    "north dakota",
    "ohio",
    "oklahoma",
    "oregon",
    "pennsylvania",
    "puerto rico",
    "rhode island",
    "south carolina",
    "south dakota",
    "tennessee",
    "texas",
    "utah",
    "vermont",
    "virginia",
    "washington",
    "west virginia",
    "wisconsin",
    "wyoming",
)

# Uppercase 2-letter US state/territory codes (DE and IN require comma or US- prefix
# to avoid colliding with Germany "DE Bundesweit" or India "IN-..." prefixes).
_US_STATE_CODES_GENERAL = (
    "AL|AK|AZ|AR|CA|CO|CT|FL|GA|HI|ID|IL|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|"
    "NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|PR|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY|DC"
)
_CA_PROVINCE_NAMES = (
    "alberta",
    "british columbia",
    "manitoba",
    "new brunswick",
    "newfoundland",
    "newfoundland and labrador",
    "nova scotia",
    "ontario",
    "prince edward island",
    "quebec",
    "québec",
    "saskatchewan",
)
_CA_PROVINCE_CODES = "AB|BC|MB|NB|NL|NS|NT|NU|ON|PE|QC|SK|YT"

_US_CITIES = (
    "ann arbor",
    "atlanta",
    "austin",
    "bellevue",
    "boston",
    "boulder",
    "brooklyn",
    "burbank",
    "cape canaveral",
    "chicago",
    "costa mesa",
    "dallas",
    "denver",
    "detroit",
    "devens",
    "el segundo",
    "everett",
    "foster city",
    "fremont",
    "greenville",
    "hawthorne",
    "houston",
    "huntsville",
    "irvine",
    "long beach",
    "longmont",
    "los altos",
    "los angeles",
    "milwaukee",
    "minneapolis",
    "mountain view",
    "needham",
    "new york",
    "palo alto",
    "pasadena",
    "phoenix",
    "pittsburgh",
    "redmond",
    "san carlos",
    "san diego",
    "san francisco",
    "san jose",
    "san mateo",
    "santa clara",
    "schenectady",
    "seattle",
    "st. paul",
    "sunnyvale",
    "tucson",
    "waltham",
    "warren",
)
_CA_CITIES = (
    "calgary",
    "edmonton",
    "kitchener",
    "mississauga",
    "montreal",
    "montréal",
    "ottawa",
    "toronto",
    "vancouver",
    "waterloo",
)
_GB_CITIES = (
    "belfast",
    "birmingham",
    "bristol",
    "coventry",
    "derby",
    "edinburgh",
    "farnborough",
    "glasgow",
    "leeds",
    "london",
    "manchester",
    "oxford",
    "sheffield",
    "southampton",
)

_FOREIGN_COUNTRIES = (
    "argentina",
    "australia",
    "austria",
    "belgium",
    "brazil",
    "bulgaria",
    "chile",
    "china",
    "colombia",
    "costa rica",
    "croatia",
    "czech",
    "czechia",
    "denmark",
    "deutschland",
    "egypt",
    "estonia",
    "finland",
    "france",
    "germany",
    "greece",
    "hong kong",
    "hungary",
    "india",
    "indonesia",
    "ireland",
    "israel",
    "italy",
    "japan",
    "korea",
    "latvia",
    "lithuania",
    "luxembourg",
    "malaysia",
    "mexico",
    "morocco",
    "netherlands",
    "new zealand",
    "norway",
    "philippines",
    "poland",
    "portugal",
    "romania",
    "saudi arabia",
    "serbia",
    "singapore",
    "slovakia",
    "slovenia",
    "south africa",
    "south korea",
    "spain",
    "sweden",
    "switzerland",
    "taiwan",
    "thailand",
    "turkey",
    "türkiye",
    "ukraine",
    "united arab emirates",
    "vietnam",
)

_FOREIGN_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(name) for name in _FOREIGN_COUNTRIES) + r")\b"
    r"|(?:,\s*(?:AU|BR|CH|CN|CZ|DK|ES|FI|FR|HK|IE|IT|JP|KR|MX|MY|NO|NZ|PL|PT|RO|SE|SG|TH|TW|VN|ZA)\b)"
    r"|(?:^(?:DE|FR|ES|IT|NL|PL|CH|SE|IN|CN|JP|KR|AU|NZ|MX|BR)\b(?:\s|-))",
    re.IGNORECASE,
)

_US_EXPLICIT_RE = re.compile(
    r"\b(?:united states(?: of america)?|usa|u\.s\.a\.?|u\.s\.)\b"
    r"|(?:^|[,;\s(\[])US(?:$|[,;\s)\]-])"
    r"|\b(?:" + "|".join(re.escape(name) for name in _US_STATE_NAMES) + r")\b",
    re.IGNORECASE,
)
_US_CODE_RE = re.compile(
    rf"(?:,\s*|\s+)(?:{_US_STATE_CODES_GENERAL})(?=$|[\s,;)\]-])"
    rf"|^(?:{_US_STATE_CODES_GENERAL})(?=-|\s)"
    rf"|(?:,\s*|US-)(?:DE|IN)(?=$|[\s,;)\]-])"
)
_CA_EXPLICIT_RE = re.compile(
    r"\b(?:canada)\b"
    r"|\b(?:" + "|".join(re.escape(name) for name in _CA_PROVINCE_NAMES) + r")\b",
    re.IGNORECASE,
)
_CA_CODE_RE = re.compile(
    rf"(?:,\s*|\s+)(?:{_CA_PROVINCE_CODES})(?=$|[\s,;)\]-])"
    rf"|(?:^|-)CAN(?=$|[\s,;\d-])"
)
_GB_EXPLICIT_RE = re.compile(
    r"\b(?:united kingdom|great britain|england|scotland|wales|northern ireland|u\.k\.)\b"
    r"|(?:^|[,;\s(\[-])(?:UK|GB|GBR)(?=$|[,;\s)\]-])",
    re.IGNORECASE,
)

_US_CITY_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(city) for city in _US_CITIES) + r")\b",
    re.IGNORECASE,
)
_CA_CITY_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(city) for city in _CA_CITIES) + r")\b",
    re.IGNORECASE,
)
_GB_CITY_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(city) for city in _GB_CITIES) + r")\b",
    re.IGNORECASE,
)


def classify_country(location_text: str | None) -> str | None:
    """Classify a location string into 'US', 'CA', 'GB', 'OTHER', or None."""
    if not location_text or not location_text.strip():
        return None

    text = " ".join(location_text.split())

    # Explicit country names/codes take priority (e.g. "London-Ontario-Canada" -> CA,
    # "CAN03: Carrier-Charlotte... USA" -> US, "Belfast, United Kingdom" -> GB).
    if _US_EXPLICIT_RE.search(text):
        return "US"
    if _CA_EXPLICIT_RE.search(text):
        return "CA"
    if _GB_EXPLICIT_RE.search(text):
        return "GB"

    # Explicit foreign countries/ISO prefixes reject before city/state heuristics
    # (prevents "DE Bundesweit" or "Munich, BY" from matching).
    if _FOREIGN_RE.search(text):
        return "OTHER"

    if _US_CODE_RE.search(text):
        return "US"
    if _CA_CODE_RE.search(text):
        return "CA"

    if _CA_CITY_RE.search(text):
        return "CA"
    if _US_CITY_RE.search(text):
        return "US"
    if _GB_CITY_RE.search(text):
        return "GB"

    return None


def is_allowed_location(
    location_text: str | None,
    allowed_countries: tuple[str, ...],
    *,
    allow_unknown: bool = True,
) -> bool:
    """Return True if location_text satisfies allowed_countries."""
    if not allowed_countries:
        return True

    country = classify_country(location_text)
    if country is None:
        return allow_unknown
    return country in {code.upper() for code in allowed_countries}
