import json
from pathlib import Path

import httpx
import pytest

from scrapers.extraction.ats import detect_ats_board, extract_from_board


def test_detect_ats_board_identifies_all_supported_providers():
    gh = detect_ats_board("https://job-boards.greenhouse.io/andurilindustries")
    assert gh is not None
    assert gh.provider == "greenhouse"
    assert gh.token == "andurilindustries"

    lv = detect_ats_board("https://jobs.lever.co/cfsenergy")
    assert lv is not None
    assert lv.provider == "lever"
    assert lv.token == "cfsenergy"

    ab = detect_ats_board("https://jobs.ashbyhq.com/base-power")
    assert ab is not None
    assert ab.provider == "ashby"
    assert ab.token == "base-power"

    wd = detect_ats_board("https://boeing.wd1.myworkdayjobs.com/en-US/EXTERNAL_CAREERS")
    assert wd is not None
    assert wd.provider == "workday"
    assert wd.token == "boeing"
    assert wd.locale == "en-US"
    assert wd.site == "EXTERNAL_CAREERS"

    wd_no_locale = detect_ats_board("https://cat.wd5.myworkdayjobs.com/CaterpillarCareers")
    assert wd_no_locale is not None
    assert wd_no_locale.locale is None
    assert wd_no_locale.site == "CaterpillarCareers"


def test_detect_ats_board_skips_filtered_or_custom_urls():
    assert detect_ats_board("https://jobs.lever.co/palantir?commitment=Intern") is None
    assert detect_ats_board("https://www.spacex.com/careers") is None


def test_all_configured_company_urls_match_ats_detector():
    config_path = Path(__file__).resolve().parent.parent / "config" / "company_urls.json"
    companies = json.loads(config_path.read_text(encoding="utf-8"))["companies"]
    assert len(companies) == 50
    for company in companies:
        board = detect_ats_board(company["url"])
        assert board is not None, f"Unrecognized ATS URL for {company['name']}: {company['url']}"


@pytest.mark.asyncio
async def test_extract_greenhouse_candidates():
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "https://boards-api.greenhouse.io/v1/boards/spacex/jobs"
        return httpx.Response(
            200,
            json={
                "jobs": [
                    {
                        "id": 101,
                        "title": "Propulsion Engineer I",
                        "absolute_url": "https://job-boards.greenhouse.io/spacex/jobs/101",
                        "location": {"name": "Hawthorne, CA"},
                        "departments": [{"name": "Propulsion"}],
                        "first_published": "2026-10-01T00:00:00Z",
                    }
                ]
            },
        )

    board = detect_ats_board("https://job-boards.greenhouse.io/spacex")
    assert board is not None
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        candidates = await extract_from_board(board, client=client)

    assert len(candidates) == 1
    assert candidates[0].title_text == "Propulsion Engineer I"
    assert candidates[0].location == "Hawthorne, CA"
    assert candidates[0].url == "https://job-boards.greenhouse.io/spacex/jobs/101"
    assert candidates[0].source == "ats:greenhouse"


@pytest.mark.asyncio
async def test_extract_workday_paginates_and_handles_zero_total_on_later_pages():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        calls.append(body["offset"])
        if body["offset"] == 0:
            items = [
                {
                    "title": f"Mechanical Engineer {i}",
                    "externalPath": f"/job/Boston-MA/Mechanical-Engineer-{i}_REQ{i}",
                    "locationsText": "Boston, MA",
                    "postedOn": "Posted Today",
                }
                for i in range(20)
            ]
            return httpx.Response(200, json={"total": 21, "jobPostings": items})

        return httpx.Response(
            200,
            json={
                "total": 0,
                "jobPostings": [
                    {
                        "title": "Thermal Engineer",
                        "externalPath": "/job/Boston-MA/Thermal-Engineer_REQ21",
                        "locationsText": "Waltham, MA",
                        "postedOn": "Posted Today",
                    }
                ],
            },
        )

    board = detect_ats_board(
        "https://bostondynamics.wd1.myworkdayjobs.com/en-US/Boston_Dynamics"
    )
    assert board is not None
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        candidates = await extract_from_board(board, client=client)

    assert calls == [0, 20]
    assert len(candidates) == 21
    assert candidates[-1].title_text == "Thermal Engineer"
    assert candidates[-1].location == "Waltham, MA"
    assert (
        candidates[-1].url
        == "https://bostondynamics.wd1.myworkdayjobs.com/en-US/Boston_Dynamics/job/Boston-MA/Thermal-Engineer_REQ21"
    )
    assert candidates[-1].source == "ats:workday"


@pytest.mark.asyncio
async def test_extract_ashby_skips_unlisted_and_preserves_location():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "jobs": [
                    {
                        "title": "Robotics Hardware Engineer",
                        "jobUrl": "https://jobs.ashbyhq.com/skydio/abc",
                        "location": "San Mateo, CA",
                        "employmentType": "FullTime",
                        "isListed": True,
                    },
                    {
                        "title": "Hidden Mechanical Engineer",
                        "jobUrl": "https://jobs.ashbyhq.com/skydio/hidden",
                        "location": "San Mateo, CA",
                        "isListed": False,
                    },
                ]
            },
        )

    board = detect_ats_board("https://jobs.ashbyhq.com/skydio")
    assert board is not None
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        candidates = await extract_from_board(board, client=client)

    assert len(candidates) == 1
    assert candidates[0].title_text == "Robotics Hardware Engineer"
    assert candidates[0].location == "San Mateo, CA"
    assert candidates[0].source == "ats:ashby"


@pytest.mark.asyncio
async def test_extract_lever_candidates():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=[
                {
                    "text": "Propulsion Test Engineer",
                    "hostedUrl": "https://jobs.lever.co/hermeus/123",
                    "categories": {
                        "location": "Atlanta, GA",
                        "commitment": "Full-time",
                        "team": "Propulsion",
                    },
                }
            ],
        )

    board = detect_ats_board("https://jobs.lever.co/hermeus")
    assert board is not None
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        candidates = await extract_from_board(board, client=client)

    assert len(candidates) == 1
    assert candidates[0].title_text == "Propulsion Test Engineer"
    assert candidates[0].location == "Atlanta, GA"
    assert candidates[0].source == "ats:lever"
