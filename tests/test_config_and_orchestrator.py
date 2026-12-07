import json

import pytest

from config.loader import AppConfig, CompanyConfig, ConfigError, KeywordConfig, load_app_config
from main import JobScrapingOrchestrator
from models.job_posting import JobPosting


class FakeSupabaseService:
    def __init__(self):
        self.initialized = False

    async def initialize(self):
        self.initialized = True

    async def insert_multiple_jobs(self, jobs):
        return jobs

    async def get_job_stats(self):
        return {"total_jobs": 0, "companies": {}, "recent_jobs": 0}

    async def cleanup_old_jobs(self, days_to_keep: int = 90):
        return None


class FakeDiscordService:
    def __init__(self):
        self.closed = False
        self.webhook_url = "https://discord.com/api/webhooks/fake/token"
        self.sent_jobs = []

    async def send_multiple_notifications(self, jobs):
        self.sent_jobs.extend(jobs)
        return len(jobs)

    async def aclose(self):
        self.closed = True


def test_load_app_config_rejects_invalid_json(tmp_path):
    companies_path = tmp_path / "company_urls.json"
    keywords_path = tmp_path / "keywords.json"
    companies_path.write_text("{not valid json", encoding="utf-8")
    keywords_path.write_text(
        json.dumps(
            {
                "role_keywords": ["mechanical engineer"],
                "exclude_keywords": ["intern"],
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ConfigError):
        load_app_config(companies_path=companies_path, keywords_path=keywords_path)


def test_load_app_config_allows_empty_company_list(tmp_path):
    companies_path = tmp_path / "company_urls.json"
    keywords_path = tmp_path / "keywords.json"
    companies_path.write_text(json.dumps({"companies": []}), encoding="utf-8")
    keywords_path.write_text(
        json.dumps(
            {
                "role_keywords": [],
                "exclude_keywords": [],
                "context_exclude_keywords": [],
            }
        ),
        encoding="utf-8",
    )

    config = load_app_config(companies_path=companies_path, keywords_path=keywords_path)

    assert config.companies == ()
    assert config.keywords.role_keywords == ()
    assert config.keywords.exclude_keywords == ()
    assert config.keywords.context_exclude_keywords == ()


def test_load_app_config_defaults_optional_exclusions(tmp_path):
    companies_path = tmp_path / "company_urls.json"
    keywords_path = tmp_path / "keywords.json"
    companies_path.write_text(json.dumps({"companies": []}), encoding="utf-8")
    keywords_path.write_text(
        json.dumps({"role_keywords": ["mechanical engineer"]}),
        encoding="utf-8",
    )

    config = load_app_config(companies_path=companies_path, keywords_path=keywords_path)

    assert config.keywords.role_keywords == ("mechanical engineer",)
    assert config.keywords.exclude_keywords == ()
    assert config.keywords.context_exclude_keywords == ()


@pytest.mark.asyncio
async def test_orchestrator_filters_companies_case_insensitively():
    orchestrator = JobScrapingOrchestrator(
        enable_discord=False,
        app_config=AppConfig(
            companies=(
                CompanyConfig(name="Anduril", url="https://example.com/anduril"),
                CompanyConfig(name="Rivian", url="https://example.com/rivian"),
            ),
            keywords=KeywordConfig(
                role_keywords=("mechanical engineer",),
                exclude_keywords=("intern",),
            ),
        ),
        supabase_service=FakeSupabaseService(),
        discord_service=FakeDiscordService(),
    )

    async def fake_scrape_company(company):
        return [
            JobPosting(
                company=company.name,
                title=f"{company.name} Mechanical Engineer",
                url=f"https://example.com/{company.name.lower()}",
            )
        ]

    orchestrator.scrape_company = fake_scrape_company

    jobs_by_company = await orchestrator.run_all_scrapers(company_filter="AND")

    assert list(jobs_by_company) == ["Anduril"]
    assert jobs_by_company["Anduril"][0].title == "Anduril Mechanical Engineer"


@pytest.mark.asyncio
async def test_orchestrator_routes_confirmed_new_grad_jobs_to_second_table_and_webhook():
    main_db = FakeSupabaseService()
    new_grad_db = FakeSupabaseService()
    main_discord = FakeDiscordService()
    new_grad_discord = FakeDiscordService()

    orchestrator = JobScrapingOrchestrator(
        enable_discord=True,
        app_config=AppConfig(
            companies=(CompanyConfig(name="Anduril", url="https://example.com/anduril"),),
            keywords=KeywordConfig(
                role_keywords=("mechanical", "test"),
                new_grad_keywords=("engineer i", "new grad", "early career"),
            ),
        ),
        supabase_service=main_db,
        discord_service=main_discord,
        new_grad_supabase_service=new_grad_db,
        new_grad_discord_service=new_grad_discord,
    )

    jobs_by_company = {
        "Anduril": [
            JobPosting(
                company="Anduril",
                title="Mechanical Engineer",
                url="https://example.com/1",
                location="Costa Mesa, CA",
            ),
            JobPosting(
                company="Anduril",
                title="Mechanical Engineer I",
                url="https://example.com/2",
                location="Costa Mesa, CA",
            ),
            JobPosting(
                company="Anduril",
                title="2026 Early Career Test Engineer",
                url="https://example.com/3",
                location="Atlanta, GA",
            ),
        ]
    }

    new_jobs = await orchestrator.process_and_store_jobs(jobs_by_company)
    await orchestrator.send_notifications(new_jobs)
    new_grad_jobs = await orchestrator.process_and_store_new_grad_jobs(jobs_by_company)
    await orchestrator.send_new_grad_notifications(new_grad_jobs)

    assert len(main_discord.sent_jobs) == 3
    assert [job.title for job in new_grad_discord.sent_jobs] == [
        "2026 Early Career Test Engineer",
        "Mechanical Engineer I",
    ]
