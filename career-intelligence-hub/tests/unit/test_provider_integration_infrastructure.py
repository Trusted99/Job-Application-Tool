from datetime import datetime, timezone

import httpx
import pytest
from pydantic import ValidationError

from tests.fixtures.http_responses import response_sequence
from career_intelligence.integrations.job_discovery.http import (
    HttpClient,
    HttpClientConfig,
    HttpStatusError,
    RateLimitError,
)
from career_intelligence.integrations.job_discovery.pagination import (
    ContinuationTokenPagination,
    CursorPagination,
    OffsetPagination,
    PageNumberPagination,
    paginate,
)
from career_intelligence.integrations.job_discovery.parsing import normalize_jobs
from career_intelligence.integrations.job_discovery.schemas import NormalizedJobPosting, RawProviderResponse


def test_normalized_schema_accepts_provider_vocabulary_and_retains_raw_payload():
    item = NormalizedJobPosting(
        external_id="abc",
        job_title="Analyst",
        employer="Acme",
        employer_website="https://acme.example",
        location="Accra",
        country="GH",
        employment_type="full-time",
        seniority="junior",
        description="A role",
        application_url="https://acme.example/apply",
        posting_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
        expiry_date=None,
        raw_source_payload={"provider_field": "kept"},
    )
    assert item.title == "Analyst"
    assert item.company_name == "Acme"
    assert item.employer_website == "https://acme.example"
    assert item.raw_source_payload["provider_field"] == "kept"


def test_provider_parser_boundary_keeps_raw_response():
    raw = RawProviderResponse(status_code=200, payload={"jobs": [{"id": "x"}]}, provider="dummy")
    parsed = normalize_jobs(raw, [{"external_id": "x", "title": "Role", "raw_source_payload": raw.payload}])
    assert parsed.raw_response is raw
    assert parsed.jobs[0].external_id == "x"


def test_invalid_normalized_response_is_rejected():
    with pytest.raises(ValidationError):
        normalize_jobs(
            RawProviderResponse(status_code=200, payload={"jobs": [{}]}),
            [{"external_id": "missing-title"}],
        )


def test_missing_optional_job_fields_are_supported():
    item = NormalizedJobPosting(title="Role", raw_payload={"id": "x"})
    assert item.company_name is None
    assert item.location is None
    assert item.date_posted is None


def test_http_client_uses_mock_transport_and_closes_connection():
    transport = response_sequence([{"jobs": []}])
    with HttpClient(transport=transport) as client:
        assert client.request_json("GET", "https://provider.example/jobs") == {"jobs": []}


def test_http_client_supports_separate_connection_and_request_timeouts():
    with HttpClient(HttpClientConfig(connect_timeout_seconds=1.5, request_timeout_seconds=4.0)) as client:
        assert client._client.timeout.connect == 1.5
        assert client._client.timeout.read == 4.0


def test_http_client_classifies_exhausted_transport_timeout():
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        raise httpx.ReadTimeout("timed out", request=request)

    from career_intelligence.integrations.job_discovery.http import HttpRequestError

    with HttpClient(HttpClientConfig(max_retries=1), transport=httpx.MockTransport(handler), sleeper=lambda _: None) as client:
        with pytest.raises(HttpRequestError):
            client.request("GET", "https://provider.example/jobs")
    assert attempts == 2


def test_http_client_retries_rate_limits_and_honors_retry_after():
    attempts = 0
    delays: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(429, headers={"Retry-After": "0"}, request=request)
        return httpx.Response(200, json={"ok": True}, request=request)

    with HttpClient(HttpClientConfig(max_retries=1), transport=httpx.MockTransport(handler), sleeper=delays.append) as client:
        assert client.request_json("GET", "https://provider.example/jobs") == {"ok": True}
    assert attempts == 2
    assert delays == [0.0]


def test_http_client_classifies_non_retryable_http_errors():
    transport = httpx.MockTransport(lambda request: httpx.Response(401, request=request))
    with HttpClient(transport=transport) as client:
        with pytest.raises(HttpStatusError) as error:
            client.request("GET", "https://provider.example/jobs")
    assert error.value.status_code == 401


def test_http_client_exhausted_rate_limit_is_distinct():
    transport = httpx.MockTransport(lambda request: httpx.Response(429, headers={"Retry-After": "0"}, request=request))
    with HttpClient(HttpClientConfig(max_retries=0), transport=transport) as client:
        with pytest.raises(RateLimitError):
            client.request("GET", "https://provider.example/jobs")


@pytest.mark.parametrize("strategy,expected", [
    (PageNumberPagination(page_size=2), [{"page": 1, "page_size": 2}, {"page": 2, "page_size": 2}]),
    (OffsetPagination(page_size=2), [{"offset": 0, "limit": 2}, {"offset": 2, "limit": 2}]),
    (CursorPagination(), [{}, {"cursor": "next"}]),
    (ContinuationTokenPagination(), [{}, {"continuation_token": "next"}]),
])
def test_pagination_strategies_are_provider_agnostic(strategy, expected):
    calls: list[dict] = []

    def fetch(params):
        calls.append(params.copy())
        if isinstance(strategy, (CursorPagination, ContinuationTokenPagination)):
            return {"next_cursor": "next"} if isinstance(strategy, CursorPagination) and len(calls) == 1 else ({"continuation_token": "next"} if len(calls) == 1 else {})
        return {"results": [{"id": 1}, {"id": 2}] if len(calls) == 1 else [{"id": 3}], "has_more": len(calls) == 1}

    list(paginate(fetch, strategy, max_pages=2))
    assert calls == expected
