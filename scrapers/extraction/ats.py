"""
Direct public ATS JSON feed extraction for Greenhouse, Workday, Lever, and Ashby.
"""
from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote, urlsplit

import httpx

from scrapers.types import JobCandidate
from utils.urls import canonicalize_url

_GREENHOUSE_HOSTS = {
    "job-boards.greenhouse.io": "boards-api.greenhouse.io",
    "boards.greenhouse.io": "boards-api.greenhouse.io",
    "job-boards.eu.greenhouse.io": "boards-api.eu.greenhouse.io",
    "boards.eu.greenhouse.io": "boards-api.eu.greenhouse.io",
}
_LEVER_HOSTS = {
    "jobs.lever.co": "api.lever.co",
    "jobs.eu.lever.co": "api.eu.lever.co",
}
_WORKDAY_PAGE_SIZE = 20
_WORKDAY_MAX_PAGES = 250
_LEVER_PAGE_SIZE = 100
_LEVER_MAX_PAGES = 50


@dataclass(frozen=True)
class AtsBoard:
    """Parsed ATS board target."""

    provider: str
    token: str
    origin: str
    api_host: str | None = None
    locale: str | None = None
    site: str | None = None


def detect_ats_board(url: str) -> AtsBoard | None:
    """Identify an unfiltered public ATS board URL."""
    parsed = urlsplit(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    if parsed.query:
        return None

    host = (parsed.hostname or "").casefold()
    origin = f"{parsed.scheme.lower()}://{parsed.netloc.lower()}"
    parts = [part for part in parsed.path.split("/") if part]

    if host in _GREENHOUSE_HOSTS and len(parts) == 1:
        return AtsBoard(
            provider="greenhouse",
            token=parts[0],
            origin=origin,
            api_host=_GREENHOUSE_HOSTS[host],
        )

    if host in _LEVER_HOSTS and len(parts) == 1:
        return AtsBoard(
            provider="lever",
            token=parts[0],
            origin=origin,
            api_host=_LEVER_HOSTS[host],
        )

    if host == "jobs.ashbyhq.com" and len(parts) == 1:
        return AtsBoard(
            provider="ashby",
            token=parts[0],
            origin=origin,
            api_host="api.ashbyhq.com",
        )

    if host.endswith(".myworkdayjobs.com") and ".wd" in host and len(parts) in {1, 2}:
        tenant = host.split(".")[0]
        if not tenant:
            return None
        locale = parts[0] if len(parts) == 2 else None
        site = parts[-1]
        return AtsBoard(
            provider="workday",
            token=tenant,
            origin=origin,
            locale=locale,
            site=site,
        )

    return None


async def extract_from_board(
    board: AtsBoard,
    client: httpx.AsyncClient | None = None,
) -> list[JobCandidate]:
    """Fetch and normalize job candidates from a detected ATS public API."""
    if client is not None:
        return await _dispatch(board, client)

    async with httpx.AsyncClient(
        timeout=25.0,
        follow_redirects=True,
        headers={"Accept": "application/json", "User-Agent": "Mozilla/5.0"},
    ) as managed_client:
        return await _dispatch(board, managed_client)


async def _dispatch(board: AtsBoard, client: httpx.AsyncClient) -> list[JobCandidate]:
    if board.provider == "greenhouse":
        return await _extract_greenhouse(board, client)
    if board.provider == "lever":
        return await _extract_lever(board, client)
    if board.provider == "ashby":
        return await _extract_ashby(board, client)
    if board.provider == "workday":
        return await _extract_workday(board, client)
    raise ValueError(f"Unsupported ATS provider: {board.provider}")


async def _extract_greenhouse(board: AtsBoard, client: httpx.AsyncClient) -> list[JobCandidate]:
    api_host = board.api_host or "boards-api.greenhouse.io"
    token = quote(board.token, safe="")
    response = await client.get(f"https://{api_host}/v1/boards/{token}/jobs")
    response.raise_for_status()
    payload = response.json()
    raw_jobs = payload.get("jobs") or []
    if not isinstance(raw_jobs, list):
        raise ValueError("Invalid Greenhouse jobs payload")

    candidates: list[JobCandidate] = []
    for job in raw_jobs:
        if not isinstance(job, dict):
            continue
        title = _clean_text(job.get("title"))
        if not title:
            continue
        job_id = job.get("id")
        raw_url = job.get("absolute_url") or (
            f"{board.origin}/{token}/jobs/{job_id}" if job_id is not None else ""
        )
        url = canonicalize_url(str(raw_url))
        location = _clean_text((job.get("location") or {}).get("name") if isinstance(job.get("location"), dict) else "")
        departments = [
            _clean_text(dept.get("name"))
            for dept in (job.get("departments") or [])
            if isinstance(dept, dict) and dept.get("name")
        ]
        posted_at = _clean_text(job.get("first_published") or job.get("updated_at"))
        context = _join_parts(title, location, *departments, posted_at)
        candidates.append(
            JobCandidate(
                title_text=title,
                context_text=context,
                url=url or None,
                location=location or None,
                posted_at=posted_at or None,
                source="ats:greenhouse",
            )
        )
    return candidates


async def _extract_lever(board: AtsBoard, client: httpx.AsyncClient) -> list[JobCandidate]:
    api_host = board.api_host or "api.lever.co"
    token = quote(board.token, safe="")
    endpoint = f"https://{api_host}/v0/postings/{token}"
    candidates: list[JobCandidate] = []
    offset = 0

    for _ in range(_LEVER_MAX_PAGES):
        response = await client.get(
            endpoint,
            params={"mode": "json", "skip": offset, "limit": _LEVER_PAGE_SIZE},
        )
        response.raise_for_status()
        raw_jobs = response.json()
        if not isinstance(raw_jobs, list):
            raise ValueError("Invalid Lever postings payload")

        for job in raw_jobs:
            if not isinstance(job, dict):
                continue
            title = _clean_text(job.get("text"))
            if not title:
                continue
            url = canonicalize_url(str(job.get("hostedUrl") or ""))
            categories = job.get("categories") if isinstance(job.get("categories"), dict) else {}
            location = _clean_text(categories.get("location"))
            commitment = _clean_text(categories.get("commitment"))
            team = _clean_text(categories.get("team"))
            department = _clean_text(categories.get("department"))
            workplace_type = _clean_text(job.get("workplaceType"))
            context = _join_parts(title, location, commitment, team, department, workplace_type)
            candidates.append(
                JobCandidate(
                    title_text=title,
                    context_text=context,
                    url=url or None,
                    location=location or None,
                    source="ats:lever",
                )
            )

        if len(raw_jobs) < _LEVER_PAGE_SIZE:
            break
        offset += len(raw_jobs)

    return candidates


async def _extract_ashby(board: AtsBoard, client: httpx.AsyncClient) -> list[JobCandidate]:
    token = quote(board.token, safe="")
    response = await client.get(f"https://api.ashbyhq.com/posting-api/job-board/{token}")
    response.raise_for_status()
    payload = response.json()
    raw_jobs = payload.get("jobs") or []
    if not isinstance(raw_jobs, list):
        raise ValueError("Invalid Ashby jobs payload")

    candidates: list[JobCandidate] = []
    for job in raw_jobs:
        if not isinstance(job, dict):
            continue
        if job.get("isListed") is False:
            continue
        title = _clean_text(job.get("title"))
        if not title:
            continue
        url = canonicalize_url(str(job.get("jobUrl") or ""))
        location = _clean_text(job.get("location"))
        employment_type = _clean_text(job.get("employmentType"))
        department = _clean_text(job.get("department"))
        team = _clean_text(job.get("team"))
        posted_at = _clean_text(job.get("publishedAt"))
        context = _join_parts(title, location, employment_type, department, team, posted_at)
        candidates.append(
            JobCandidate(
                title_text=title,
                context_text=context,
                url=url or None,
                location=location or None,
                posted_at=posted_at or None,
                source="ats:ashby",
            )
        )
    return candidates


async def _extract_workday(board: AtsBoard, client: httpx.AsyncClient) -> list[JobCandidate]:
    if not board.site:
        raise ValueError("Missing Workday site name")

    tenant = quote(board.token, safe="")
    site = quote(board.site, safe="")
    endpoint = f"{board.origin}/wday/cxs/{tenant}/{site}/jobs"
    candidates: list[JobCandidate] = []
    seen_urls: set[str] = set()
    expected_total: int | None = None
    offset = 0

    for _ in range(_WORKDAY_MAX_PAGES):
        query = {
            "limit": _WORKDAY_PAGE_SIZE,
            "offset": offset,
            "searchText": "",
            "appliedFacets": {},
        }
        payload = await _post_workday_page(client, endpoint, query)
        raw_jobs = payload.get("jobPostings") or []
        if not isinstance(raw_jobs, list):
            raise ValueError("Invalid Workday jobPostings payload")

        if any(not _has_workday_fields(item) for item in raw_jobs):
            payload = await _post_workday_page(client, endpoint, query)
            retry_jobs = payload.get("jobPostings") or []
            if isinstance(retry_jobs, list):
                raw_jobs = retry_jobs

        total = payload.get("total")
        if expected_total is None and isinstance(total, int) and not isinstance(total, bool) and total >= 0:
            expected_total = total

        for listing in raw_jobs:
            if not _has_workday_fields(listing):
                continue
            title = _clean_text(listing.get("title"))
            external_path = str(listing.get("externalPath") or "").strip()
            if not title or not external_path.startswith("/"):
                continue

            prefix = f"/{quote(board.locale, safe='')}/{site}" if board.locale else f"/{site}"
            url = canonicalize_url(f"{board.origin}{prefix}{external_path}")
            if not url or url in seen_urls:
                continue
            seen_urls.add(url)

            location = _clean_text(listing.get("locationsText"))
            posted_at = _clean_text(listing.get("postedOn"))
            bullets = [
                _clean_text(item)
                for item in (listing.get("bulletFields") or [])
                if isinstance(item, str)
            ]
            context = _join_parts(title, location, posted_at, *bullets)
            candidates.append(
                JobCandidate(
                    title_text=title,
                    context_text=context,
                    url=url,
                    location=location or None,
                    posted_at=posted_at or None,
                    source="ats:workday",
                )
            )

        offset += len(raw_jobs)
        if not raw_jobs:
            break
        if expected_total is not None and offset >= expected_total:
            break

    return candidates


async def _post_workday_page(
    client: httpx.AsyncClient,
    endpoint: str,
    query: dict,
) -> dict:
    response = await client.post(
        endpoint,
        json=query,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise ValueError("Invalid Workday response object")
    return payload


def _has_workday_fields(listing: object) -> bool:
    if not isinstance(listing, dict):
        return False
    return all(
        isinstance(listing.get(key), str) and listing[key].strip()
        for key in ("externalPath", "title")
    )


def _clean_text(value: object) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(value.split())


def _join_parts(*parts: str) -> str:
    return " ".join(part for part in parts if part)
