from pathlib import Path

from config.loader import KeywordConfig, load_app_config
from scrapers.matching import KeywordMatcher, normalize_text
from scrapers.types import JobCandidate


def test_normalize_text_folds_punctuation_and_spacing():
    assert normalize_text(" R&D / GD&T   Co-op ") == "r d gd t co op"


def test_matcher_accepts_mechanical_engineering_title():
    matcher = KeywordMatcher(
        KeywordConfig(
            role_keywords=("mechanical engineer", "propulsion engineer", "mep engineer"),
            exclude_keywords=("intern", "senior", "software"),
            context_exclude_keywords=("intern", "internship", "co-op"),
        )
    )

    result = matcher.match_candidate(
        JobCandidate(
            title_text="Mechanical Engineer I",
            context_text="Full-time | Detroit, MI",
            url="https://example.com/jobs/1",
        )
    )

    assert result is not None
    assert "mechanical engineer" in result.matched_role_keywords
    assert result.used_context is False


def test_matcher_rejects_excluded_title_keywords():
    matcher = KeywordMatcher(
        KeywordConfig(
            role_keywords=("mechanical engineer", "robotics engineer"),
            exclude_keywords=("intern", "senior", "iii", "software", "technician"),
            context_exclude_keywords=("internship",),
        )
    )

    for title in (
        "Senior Mechanical Engineer",
        "Mechanical Engineer III",
        "Mechanical Engineering Intern",
        "Robotics Software Engineer",
        "Mechanical Engineer Technician",
    ):
        result = matcher.match_candidate(
            JobCandidate(
                title_text=title,
                context_text="Full-time",
                url="https://example.com/jobs/2",
            )
        )
        assert result is None, f"Expected title to be rejected: {title}"


def test_matcher_rejects_excluded_context_employment_type():
    matcher = KeywordMatcher(
        KeywordConfig(
            role_keywords=("manufacturing engineer",),
            exclude_keywords=("intern", "senior"),
            context_exclude_keywords=("intern", "internship", "co-op"),
        )
    )

    result = matcher.match_candidate(
        JobCandidate(
            title_text="Manufacturing Engineer",
            context_text="Manufacturing Engineer | Summer Internship | Austin, TX",
            url="https://example.com/jobs/3",
        )
    )

    assert result is None


def test_matcher_allows_new_grad_and_university_context():
    matcher = KeywordMatcher(
        KeywordConfig(
            role_keywords=("thermal engineer",),
            exclude_keywords=("intern", "senior"),
            context_exclude_keywords=("intern", "internship", "co-op"),
        )
    )

    result = matcher.match_candidate(
        JobCandidate(
            title_text="Thermal Engineer - New Grad",
            context_text="University Recruiting | Full-Time | Hawthorne, CA",
            url="https://example.com/jobs/4",
        )
    )

    assert result is not None
    assert "thermal engineer" in result.matched_role_keywords


def test_matcher_requires_role_keyword_in_title():
    matcher = KeywordMatcher(
        KeywordConfig(
            role_keywords=("propulsion engineer",),
            exclude_keywords=("intern",),
        )
    )

    result = matcher.match_candidate(
        JobCandidate(
            title_text="Accountant",
            context_text="Propulsion Engineer team support",
            url="https://example.com/jobs/5",
        )
    )

    assert result is None


def test_configured_keywords_match_entry_level_genres_and_filter_noise():
    config_dir = Path(__file__).resolve().parent.parent / "config"
    app_config = load_app_config(
        companies_path=config_dir / "company_urls.json",
        keywords_path=config_dir / "keywords.json",
    )
    matcher = KeywordMatcher(app_config.keywords)

    should_match = [
        ("Mechanical Engineer I", "Full-time | Boston, MA"),
        ("Engineer, Mechanical", "Full-time | Seattle, WA"),
        ("New Grad Propulsion Test Engineer", "Hawthorne, CA"),
        ("Entry Level MEP Design Engineer (HVAC/Plumbing)", "Chicago, IL"),
        ("CFD / Thermal Analysis Engineer", "San Jose, CA"),
        ("Project Manager - Construction", "Austin, TX"),
        ("Associate Project Manager - Construction", "Austin, TX"),
        ("Project Engineer - Energy Systems", "Houston, TX"),
        ("Battery Pack Mechanical Engineer", "Palo Alto, CA"),
        ("Robotics Hardware Engineer", "Waltham, MA"),
        ("Nuclear Reactor Thermal Hydraulics Engineer", "Lynchburg, VA"),
        ("Manufacturing Process Engineer - Medical Devices", "Minneapolis, MN"),
        ("Additive Manufacturing & Tooling Engineer", "Redmond, WA"),
        ("Structural Dynamics & NVH Engineer", "Irvine, CA"),
        ("Early Career Engineer (EIT)", "Denver, CO"),
    ]
    for title, context in should_match:
        result = matcher.match_candidate(
            JobCandidate(
                title_text=title,
                context_text=context,
                location=context,
                url="https://example.com/jobs/match",
            )
        )
        assert result is not None, f"Expected match for {title!r}"

    should_reject = [
        ("Mechanical Engineering Intern", "Summer 2026"),
        ("Manufacturing Co-op", "Fall 2026"),
        ("Senior Mechanical Engineer", "Full-time"),
        ("Staff Thermal Engineer", "Full-time"),
        ("Principal Manufacturing Engineer", "Full-time"),
        ("Director of Mechanical Engineering", "Full-time"),
        ("CNC Machinist", "Full-time"),
        ("Manufacturing Assembly Operator", "Full-time"),
        ("Mechanical Engineer I", "Bangalore, India"),
        ("Accountant", "Full-time"),
    ]
    for title, context in should_reject:
        result = matcher.match_candidate(
            JobCandidate(
                title_text=title,
                context_text=context,
                location=context,
                url="https://example.com/jobs/reject",
            )
        )
        assert result is None, f"Expected rejection for {title!r} ({context!r})"


def test_new_grad_title_matcher_matches_confirmed_new_grad_terms():
    config_dir = Path(__file__).resolve().parent.parent / "config"
    app_config = load_app_config(
        companies_path=config_dir / "company_urls.json",
        keywords_path=config_dir / "keywords.json",
    )
    matcher = KeywordMatcher(app_config.keywords)

    for title in (
        "Mechanical Engineer I",
        "Thermal Engineer 1",
        "Mechanical Engineer (EIT)",
        "Engineer in Training - Propulsion",
        "New Grad Robotics Hardware Engineer",
        "2026 Early Career Test & Evaluation Engineer",
        "Early Talent Manufacturing Engineer",
    ):
        assert matcher.matches_new_grad_title(title) is True, f"Expected new-grad match: {title!r}"

    for title in (
        "Mechanical Engineer",
        "Mechanical Engineer II",
        "Manufacturing Engineer",
        "Yearly Planning Engineer",
    ):
        assert matcher.matches_new_grad_title(title) is False, f"Unexpected new-grad match: {title!r}"
