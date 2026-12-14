"""Pagination utilities for API responses."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Page:
    offset: int
    limit: int
    total: int

    @property
    def has_next(self) -> bool:
        return self.offset + self.limit < self.total

    @property
    def page_number(self) -> int:
        return (self.offset // self.limit) + 1 if self.limit > 0 else 1

    def next_offset(self) -> int | None:
        return self.offset + self.limit if self.has_next else None
