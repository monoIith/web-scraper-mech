import pytest

from config.loader import KeywordConfig
from models.job_posting import JobPosting
from scrapers.extraction import jsonld
from scrapers.scraper import Scraper, extract_candidates_from_html


class FakePage:
    def __init__(self, url, payloads):
        self.url = url
        self.payloads = payloads

    async def evaluate(self, script):
        return self.payloads


def test_scraper_extracts_title_match_from_local_html():
    scraper = Scraper("Example", "https://example.com/careers")
    keywords = KeywordConfig(
        role_keywords=("mechanical engineer",),
        exclude_keywords=("intern", "senior"),
    )
    html = """
    <main>
      <article class="job-card">
        <a href="/jobs/123">Mechanical Engineer I</a>
      </article>
    </main>
    """

    candidates = extract_candidates_from_html(html, "https://example.com/careers")
    jobs = scraper._build_job_postings(candidates, keywords)

    assert len(jobs) == 1
    assert jobs[0].title == "Mechanical Engineer I"
    assert str(jobs[0].url) == "https://example.com/jobs/123"


def test_scraper_excludes_internship_from_same_card_context():
    scraper = Scraper("Example", "https://example.com/careers")
    keywords = KeywordConfig(
        role_keywords=("manufacturing engineer",),
        exclude_keywords=("intern", "senior"),
        context_exclude_keywords=("intern", "internship"),
    )
    html = """
    <main>
      <article class="job-card">
        <h2><a href="/jobs/456">Manufacturing Engineer</a></h2>
        <p>Summer 2026 Internship</p>
      </article>
    </main>
    """

    candidates = extract_candidates_from_html(html, "https://example.com/careers")
    jobs = scraper._build_job_postings(candidates, keywords)

    assert len(jobs) == 0


def test_scraper_ignores_unrelated_page_copy():
    scraper = Scraper("Example", "https://example.com/careers")
    keywords = KeywordConfig(
        role_keywords=("mechanical engineer",),
        exclude_keywords=("intern",),
    )
    html = """
    <main>
      <section>
        <p>Join our mechanical engineer team.</p>
      </section>
      <article class="job-card">
        <a href="/jobs/789">Product Marketing Manager</a>
      </article>
    </main>
    """

    candidates = extract_candidates_from_html(html, "https://example.com/careers")
    jobs = scraper._build_job_postings(candidates, keywords)

    assert len(jobs) == 0


@pytest.mark.asyncio
async def test_jsonld_extractor_reads_job_posting_objects():
    page = FakePage(
        "https://example.com/careers",
        [
            """
            {
              "@context": "https://schema.org",
              "@type": "JobPosting",
              "title": "Propulsion Engineer I",
              "url": "/jobs/123",
              "jobLocation": {
                "address": {
                  "addressLocality": "Hawthorne",
                  "addressRegion": "CA"
                }
              },
              "datePosted": "2026-01-15"
            }
            """
        ],
    )

    candidates = await jsonld.extract_from_page(page)

    assert len(candidates) == 1
    assert candidates[0].title_text == "Propulsion Engineer I"
    assert candidates[0].url == "https://example.com/jobs/123"
    assert candidates[0].source == "jsonld"


def test_job_posting_hash_prefers_canonical_url():
    first = JobPosting(
        company="Example",
        title="Mechanical Engineer",
        url="https://example.com/jobs/123?b=2&a=1#details",
    )
    second = JobPosting(
        company="Example",
        title="Retitled Mechanical Engineer",
        url="https://example.com/jobs/123?a=1&b=2",
    )

    assert first.hash == second.hash
    assert first.hash == "example#https://example.com/jobs/123?a=1&b=2"


def test_job_posting_discord_embed_includes_location_when_present():
    with_location = JobPosting(
        company="Example",
        title="Mechanical Engineer I",
        url="https://example.com/jobs/1",
        location="Detroit, MI",
    )
    without_location = JobPosting(
        company="Example",
        title="Mechanical Engineer I",
        url="https://example.com/jobs/2",
    )

    assert with_location.to_discord_embed()["fields"] == [
        {"name": "Company", "value": "Example", "inline": True},
        {"name": "Location", "value": "Detroit, MI", "inline": True},
    ]
    assert without_location.to_discord_embed()["fields"] == [
        {"name": "Company", "value": "Example", "inline": True},
    ]
