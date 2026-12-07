"""
Keyword normalization and matching for scraper candidates.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from config.loader import KeywordConfig
from scrapers.location import is_allowed_location
from scrapers.types import JobCandidate, KeywordMatchResult

_NON_ALNUM_RE = re.compile(r"[^0-9a-z]+")
_WHITESPACE_RE = re.compile(r"\s+")


def normalize_text(value: str) -> str:
    """Normalize text for whole-word and phrase-aware matching."""
    normalized = unicodedata.normalize("NFKD", value.casefold())
    normalized = normalized.encode("ascii", "ignore").decode("ascii")
    normalized = _NON_ALNUM_RE.sub(" ", normalized)
    return _WHITESPACE_RE.sub(" ", normalized).strip()


@dataclass(frozen=True)
class _KeywordPattern:
    keyword: str
    pattern: re.Pattern[str]


class KeywordMatcher:
    """Matches candidates against configured role and exclusion keywords."""

    def __init__(self, keywords: KeywordConfig):
        self._role_patterns = self._build_patterns(keywords.role_keywords)
        self._exclude_patterns = self._build_patterns(keywords.exclude_keywords)
        self._context_exclude_patterns = self._build_patterns(
            keywords.context_exclude_keywords
        )
        # Patterns loaded from config/keywords.json -> "new_grad_keywords"
        self._new_grad_patterns = self._build_patterns(keywords.new_grad_keywords)
        self._allowed_countries = keywords.allowed_countries
        self._allow_unknown_location = keywords.allow_unknown_location

    def matches_new_grad_title(self, title: str) -> bool:
        """Return True when title contains any confirmed new-grad keyword."""
        if not self._new_grad_patterns:
            return False
        normalized_title = normalize_text(title)
        if not normalized_title:
            return False
        return bool(self._find_matches(normalized_title, self._new_grad_patterns))

    def match_candidate(self, candidate: JobCandidate) -> KeywordMatchResult | None:
        """Require a title role match, no excluded keywords, and an allowed location."""
        normalized_title = normalize_text(candidate.title_text)
        if not normalized_title:
            return None

        if self._find_matches(normalized_title, self._exclude_patterns):
            return None

        if self._context_exclude_patterns:
            normalized_context = normalize_text(candidate.context_text)
            if normalized_context and self._find_matches(
                normalized_context, self._context_exclude_patterns
            ):
                return None

        if self._allowed_countries:
            location_source = candidate.location or candidate.context_text
            if not is_allowed_location(
                location_source,
                self._allowed_countries,
                allow_unknown=self._allow_unknown_location,
            ):
                return None

        title_roles = self._find_matches(normalized_title, self._role_patterns)
        if title_roles:
            return KeywordMatchResult(
                matched_role_keywords=tuple(title_roles),
                used_context=False,
            )

        return None

    @staticmethod
    def _build_patterns(keywords: tuple[str, ...]) -> tuple[_KeywordPattern, ...]:
        patterns: list[_KeywordPattern] = []
        seen: set[str] = set()
        for keyword in keywords:
            normalized_keyword = normalize_text(keyword)
            if not normalized_keyword or normalized_keyword in seen:
                continue
            seen.add(normalized_keyword)
            patterns.append(
                _KeywordPattern(
                    keyword=keyword,
                    pattern=re.compile(
                        rf"(?<![0-9a-z]){re.escape(normalized_keyword)}(?![0-9a-z])"
                    ),
                )
            )
        return tuple(patterns)

    @staticmethod
    def _find_matches(
        normalized_text: str, patterns: tuple[_KeywordPattern, ...]
    ) -> list[str]:
        matches: list[str] = []
        for keyword_pattern in patterns:
            if keyword_pattern.pattern.search(normalized_text):
                matches.append(keyword_pattern.keyword)
        return matches
