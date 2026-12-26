"""Reusable infrastructure for external job provider integrations."""

from career_intelligence.integrations.job_discovery.http import (
    HttpClient,
    HttpClientConfig,
    HttpRequestError,
    HttpStatusError,
    RateLimitError,
)
from career_intelligence.integrations.job_discovery.pagination import (
    CursorPagination,
    ContinuationTokenPagination,
    OffsetPagination,
    PageNumberPagination,
    paginate,
)
from career_intelligence.integrations.job_discovery.schemas import NormalizedJobPosting

__all__ = [
    "HttpClient", "HttpClientConfig", "HttpRequestError", "HttpStatusError", "RateLimitError",
    "NormalizedJobPosting", "PageNumberPagination", "OffsetPagination", "CursorPagination",
    "ContinuationTokenPagination", "paginate",
]
