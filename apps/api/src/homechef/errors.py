"""Service errors: mapped to HTTP errors by the API and to {"error": ...} by the tools."""

from __future__ import annotations


class ServiceError(Exception):
    def __init__(self, detail: str, status_code: int = 400) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


class NotFound(ServiceError):
    def __init__(self, detail: str = "not_found") -> None:
        super().__init__(detail, 404)


class Conflict(ServiceError):
    def __init__(self, detail: str) -> None:
        super().__init__(detail, 409)
