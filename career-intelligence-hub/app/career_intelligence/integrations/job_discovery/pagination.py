from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from typing import Any, Protocol


class PaginationStrategy(Protocol):
    def initial_params(self) -> dict[str, Any]: ...
    def next_params(self, payload: Mapping[str, Any], params: Mapping[str, Any]) -> dict[str, Any] | None: ...


def _items(payload: Mapping[str, Any], key: str) -> list[Any]:
    value = payload.get(key, [])
    return value if isinstance(value, list) else []


@dataclass
class PageNumberPagination:
    page_param: str = "page"
    page_size_param: str = "page_size"
    page_size: int = 50
    items_key: str = "results"
    page: int = 1

    def initial_params(self) -> dict[str, Any]:
        return {self.page_param: self.page, self.page_size_param: self.page_size}

    def next_params(self, payload: Mapping[str, Any], params: Mapping[str, Any]) -> dict[str, Any] | None:
        if payload.get("has_more") is False or payload.get("next_page") is None and len(_items(payload, self.items_key)) < self.page_size:
            return None
        next_page = payload.get("next_page", int(params[self.page_param]) + 1)
        return {**params, self.page_param: next_page}


@dataclass
class OffsetPagination:
    offset_param: str = "offset"
    limit_param: str = "limit"
    page_size: int = 50
    items_key: str = "results"

    def initial_params(self) -> dict[str, Any]:
        return {self.offset_param: 0, self.limit_param: self.page_size}

    def next_params(self, payload: Mapping[str, Any], params: Mapping[str, Any]) -> dict[str, Any] | None:
        if payload.get("has_more") is False or len(_items(payload, self.items_key)) < self.page_size:
            return None
        return {**params, self.offset_param: int(params[self.offset_param]) + self.page_size}


@dataclass
class CursorPagination:
    cursor_param: str = "cursor"
    next_cursor_key: str = "next_cursor"

    def initial_params(self) -> dict[str, Any]:
        return {}

    def next_params(self, payload: Mapping[str, Any], params: Mapping[str, Any]) -> dict[str, Any] | None:
        cursor = payload.get(self.next_cursor_key)
        return {self.cursor_param: cursor} if cursor else None


@dataclass
class ContinuationTokenPagination:
    token_param: str = "continuation_token"
    next_token_key: str = "continuation_token"

    def initial_params(self) -> dict[str, Any]:
        return {}

    def next_params(self, payload: Mapping[str, Any], params: Mapping[str, Any]) -> dict[str, Any] | None:
        token = payload.get(self.next_token_key)
        return {self.token_param: token} if token else None


def paginate(fetch: Callable[[dict[str, Any]], Mapping[str, Any]], strategy: PaginationStrategy,
             *, max_pages: int = 100) -> Iterator[Mapping[str, Any]]:
    params = strategy.initial_params()
    for _ in range(max_pages):
        payload = fetch(params)
        yield payload
        next_params = strategy.next_params(payload, params)
        if next_params is None:
            return
        params = next_params
