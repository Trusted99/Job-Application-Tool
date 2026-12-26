import logging
import time
from dataclasses import dataclass, field
from email.utils import parsedate_to_datetime
from typing import Any, Callable

import httpx

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class HttpClientConfig:
    timeout_seconds: float = 20.0
    connect_timeout_seconds: float | None = None
    request_timeout_seconds: float | None = None
    max_retries: int = 2
    backoff_seconds: float = 0.25
    max_backoff_seconds: float = 30.0
    retry_status_codes: frozenset[int] = field(default_factory=lambda: frozenset({429, 500, 502, 503, 504}))


class HttpRequestError(RuntimeError):
    """A transport-level failure after retry policy was exhausted."""


class HttpStatusError(RuntimeError):
    """A non-success HTTP response that is not retryable."""

    def __init__(self, status_code: int, message: str = "HTTP request failed") -> None:
        super().__init__(f"{message} (status {status_code})")
        self.status_code = status_code


class RateLimitError(HttpStatusError):
    """A provider rejected a request because its rate limit was reached."""

    def __init__(self, status_code: int = 429, retry_after: float | None = None) -> None:
        super().__init__(status_code, "Provider rate limit reached")
        self.retry_after = retry_after


class HttpClient:
    """Small synchronous HTTP client with bounded retries and safe logging."""

    def __init__(self, config: HttpClientConfig | None = None, *, transport: httpx.BaseTransport | None = None,
                 sleeper: Callable[[float], None] = time.sleep) -> None:
        self.config = config or HttpClientConfig()
        self._sleeper = sleeper
        connect_timeout = self.config.connect_timeout_seconds or self.config.timeout_seconds
        request_timeout = self.config.request_timeout_seconds or self.config.timeout_seconds
        self._client = httpx.Client(
            timeout=httpx.Timeout(
                request_timeout,
                connect=connect_timeout,
                read=request_timeout,
                write=request_timeout,
                pool=request_timeout,
            ),
            transport=transport,
        )

    def __enter__(self) -> "HttpClient":
        return self

    def __exit__(self, exc_type: Any, exc_value: Any, traceback: Any) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    def request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        last_error: Exception | None = None
        for attempt in range(self.config.max_retries + 1):
            try:
                response = self._client.request(method, url, **kwargs)
            except httpx.TransportError as exc:
                last_error = exc
                if attempt >= self.config.max_retries:
                    raise HttpRequestError("HTTP transport failed after retries") from exc
                self._sleep(attempt)
                continue
            logger.info("job_provider_http_response", extra={
                "http_method": method, "http_status": response.status_code, "attempt": attempt + 1,
                "url_host": httpx.URL(url).host,
            })
            if response.status_code == 429:
                retry_after = self._retry_after(response)
                if attempt < self.config.max_retries:
                    self._sleep(attempt, retry_after)
                    continue
                raise RateLimitError(retry_after=retry_after)
            if response.status_code in self.config.retry_status_codes and attempt < self.config.max_retries:
                self._sleep(attempt)
                continue
            if response.is_error:
                raise HttpStatusError(response.status_code)
            return response
        raise HttpRequestError("HTTP request failed after retries") from last_error

    def request_json(self, method: str, url: str, **kwargs: Any) -> Any:
        return self.request(method, url, **kwargs).json()

    def _sleep(self, attempt: int, retry_after: float | None = None) -> None:
        delay = retry_after if retry_after is not None else self.config.backoff_seconds * (2 ** attempt)
        self._sleeper(min(max(delay, 0.0), self.config.max_backoff_seconds))

    @staticmethod
    def _retry_after(response: httpx.Response) -> float | None:
        value = response.headers.get("retry-after")
        if not value:
            return None
        try:
            return max(0.0, float(value))
        except ValueError:
            try:
                return max(0.0, parsedate_to_datetime(value).timestamp() - time.time())
            except (TypeError, ValueError, OverflowError):
                return None
