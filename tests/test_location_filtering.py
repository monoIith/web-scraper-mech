from config.loader import KeywordConfig
from scrapers.location import classify_country, is_allowed_location
from scrapers.matching import KeywordMatcher
from scrapers.types import JobCandidate


def test_classify_country_identifies_us_canada_uk_and_foreign():
    assert classify_country("Hawthorne, CA") == "US"
    assert classify_country("Chicago, IL") == "US"
    assert classify_country("Indianapolis, IN") == "US"
    assert classify_country("Wilmington, DE") == "US"
    assert classify_country("USA - China Lake, CA") == "US"
    assert classify_country("Boston, MA, United States") == "US"
    assert classify_country("US-AZ-TUCSON-807 ~ 1151 E Hermans Rd") == "US"
    assert classify_country("PA-Kennett Square-Tangent Energy Solutions") == "US"
    assert classify_country("Fort Smith AR 9900 Aire Cir") == "US"
    assert classify_country("Albuquerque, New Mexico") == "US"
    assert classify_country("Waltham Office (POST)") == "US"
    assert classify_country("San Francisco") == "US"
    assert classify_country("CAN03: Carrier-Charlotte, NC, USA") == "US"

    assert classify_country("London-Ontario-Canada") == "CA"
    assert classify_country("Toronto, ON") == "CA"
    assert classify_country("Vancouver, British Columbia") == "CA"

    assert classify_country("Belfast, United Kingdom") == "GB"
    assert classify_country("London, UK") == "GB"
    assert classify_country("Bristol, England") == "GB"

    assert classify_country("Bangalore, India") == "OTHER"
    assert classify_country("DE Bundesweit") == "OTHER"
    assert classify_country("Auckland, NZ") == "OTHER"
    assert classify_country("Korea, Seoul") == "OTHER"
    assert classify_country("Monterrey, Mexico") == "OTHER"
    assert classify_country("Taiwan") == "OTHER"

    assert classify_country("2 Locations") is None
    assert classify_country(None) is None


def test_is_allowed_location_respects_allow_unknown_flag():
    allowed = ("US", "CA", "GB")
    assert is_allowed_location("Detroit, MI", allowed, allow_unknown=False) is True
    assert is_allowed_location("Toronto, ON", allowed, allow_unknown=False) is True
    assert is_allowed_location("Belfast, United Kingdom", allowed, allow_unknown=False) is True
    assert is_allowed_location("Bangalore, India", allowed, allow_unknown=False) is False
    assert is_allowed_location("DE Bundesweit", allowed, allow_unknown=False) is False
    assert is_allowed_location("2 Locations", allowed, allow_unknown=False) is False
    assert is_allowed_location("2 Locations", allowed, allow_unknown=True) is True


def test_matcher_filters_by_allowed_countries():
    matcher = KeywordMatcher(
        KeywordConfig(
            role_keywords=("mechanical engineer",),
            exclude_keywords=("intern", "machinist", "operator"),
            allowed_countries=("US", "CA", "GB"),
            allow_unknown_location=False,
        )
    )

    us_job = JobCandidate(
        title_text="Mechanical Engineer I",
        context_text="Mechanical Engineer I Austin, TX",
        url="https://example.com/1",
        location="Austin, TX",
    )
    india_job = JobCandidate(
        title_text="Mechanical Engineer I",
        context_text="Mechanical Engineer I Bangalore, India",
        url="https://example.com/2",
        location="Bangalore, India",
    )
    dom_ca_job = JobCandidate(
        title_text="Mechanical Engineer I",
        context_text="Mechanical Engineer I Toronto, ON Full-Time",
        url="https://example.com/3",
        location=None,
    )

    assert matcher.match_candidate(us_job) is not None
    assert matcher.match_candidate(india_job) is None
    assert matcher.match_candidate(dom_ca_job) is not None
