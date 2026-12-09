"""
CareerIntel search provider layer.

Initial provider: SerpApi's Google Search engine.
Uses Python's standard library so no additional dependency is required.

Set SERPAPI_API_KEY in the environment before making live requests.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class SearchProviderError(RuntimeError):
    """Raised when a search provider cannot complete a request."""


class SearchConfigurationError(SearchProviderError):
    """Raised when provider configuration is missing or invalid."""


@dataclass
class SearchResult:
    """Provider-independent representation of one search result."""

    title: str
    url: str
    snippet: str = ""
    displayed_url: str = ""
    published_at: Optional[str] = None
    source: str = ""
    position: Optional[int] = None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class SearchResponse:
    """Normalized response shared by all future search providers."""

    provider: str
    query: str
    results: list[SearchResult]
    page: int
    has_more: bool
    total_results: Optional[str] = None


class SearchProvider:
    """Base interface for interchangeable search providers."""

    provider_name = "base"

    def search(
        self,
        query: str,
        *,
        page: int = 0,
        num_results: int = 10,
    ) -> SearchResponse:
        raise NotImplementedError


class SerpApiGoogleProvider(SearchProvider):
    """
    Search Google through SerpApi and normalize organic results.

    Pagination uses Google's `start` offset through SerpApi.
    A page value of 0 means the first page.
    """

    provider_name = "serpapi_google"
    endpoint = "https://serpapi.com/search.json"

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        timeout: int = 30,
        language: str = "en",
        country: Optional[str] = None,
    ):
        self.api_key = api_key or os.getenv("SERPAPI_API_KEY")
        self.timeout = timeout
        self.language = language
        self.country = country

        if not self.api_key:
            raise SearchConfigurationError(
                "SERPAPI_API_KEY is missing. Set it as an environment variable."
            )

        if timeout < 1:
            raise SearchConfigurationError("timeout must be at least 1 second.")

    def search(
        self,
        query: str,
        *,
        page: int = 0,
        num_results: int = 10,
    ) -> SearchResponse:
        query = (query or "").strip()

        if not query:
            raise ValueError("Search query cannot be empty.")

        if page < 0:
            raise ValueError("page must be zero or greater.")

        if not 1 <= num_results <= 100:
            raise ValueError("num_results must be between 1 and 100.")

        params = {
            "engine": "google",
            "q": query,
            "api_key": self.api_key,
            "hl": self.language,
            "num": num_results,
            "start": page * num_results,
        }

        if self.country:
            params["gl"] = self.country.lower()

        request_url = f"{self.endpoint}?{urlencode(params)}"
        request = Request(
            request_url,
            headers={"User-Agent": "CareerIntel/0.1"}
        )

        try:
            with urlopen(request, timeout=self.timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))

        except HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")
            raise SearchProviderError(
                f"SerpApi returned HTTP {error.code}: {detail[:500]}"
            ) from error

        except URLError as error:
            raise SearchProviderError(
                f"Could not connect to SerpApi: {error.reason}"
            ) from error

        except TimeoutError as error:
            raise SearchProviderError("SerpApi request timed out.") from error

        except json.JSONDecodeError as error:
            raise SearchProviderError(
                "SerpApi returned a response that was not valid JSON."
            ) from error

        if payload.get("error"):
            raise SearchProviderError(
                f"SerpApi error: {payload['error']}"
            )

        organic_results = payload.get("organic_results", [])
        normalized_results = []

        for item in organic_results:
            url = item.get("link")
            if not url:
                continue

            normalized_results.append(
                SearchResult(
                    title=item.get("title", "").strip(),
                    url=url.strip(),
                    snippet=item.get("snippet", "").strip(),
                    displayed_url=item.get("displayed_link", "").strip(),
                    published_at=item.get("date"),
                    source=item.get("source", ""),
                    position=item.get("position"),
                    raw=item,
                )
            )

        pagination = payload.get("serpapi_pagination") or {}

        return SearchResponse(
            provider=self.provider_name,
            query=query,
            results=normalized_results,
            page=page,
            has_more=bool(pagination.get("next")),
            total_results=(payload.get("search_information") or {}).get(
                "total_results"
            ),
        )


def get_search_provider(provider_name: Optional[str] = None) -> SearchProvider:
    """
    Provider factory.

    The factory allows future providers (e.g. Brave or Tavily) to be added
    without changing the search engine that consumes this interface.
    """
    selected = (
        provider_name or os.getenv("CAREERINTEL_SEARCH_PROVIDER", "serpapi")
    ).strip().lower()

    if selected in {"serpapi", "google", "serpapi_google"}:
        return SerpApiGoogleProvider()

    raise SearchConfigurationError(
        f"Unsupported search provider '{selected}'. "
        "Currently supported: serpapi."
    )
