"""Load the topics file and turn each topic's terms into a regular expression."""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any


class ConfigError(ValueError):
    """The topics file is missing something or has a value of the wrong kind."""


@dataclass(frozen=True)
class Term:
    """A word or phrase, optionally counted only from or until a given year."""

    text: str
    start: int | None = None
    end: int | None = None

    def applies_to(self, year: int) -> bool:
        return (self.start is None or year >= self.start) and (self.end is None or year <= self.end)

    @property
    def label(self) -> str:
        """How the term is shown on the website, e.g. ``AI (from 2010)``."""

        if self.start and self.end:
            return f"{self.text} ({self.start}-{self.end})"
        if self.start:
            return f"{self.text} (from {self.start})"
        if self.end:
            return f"{self.text} (until {self.end})"
        return self.text


@dataclass(frozen=True)
class Topic:
    """A named topic and the words or phrases that count as a mention of it."""

    name: str
    terms: tuple[Term, ...]
    pattern: re.Pattern[str]  # all terms, whatever their years
    _by_year: dict[int, re.Pattern[str] | None] = field(
        default_factory=dict, compare=False, repr=False
    )

    @property
    def labels(self) -> list[str]:
        return [t.label for t in self.terms]

    def pattern_for(self, year: int) -> re.Pattern[str] | None:
        """The pattern for the terms that apply in ``year`` (``None`` if none do)."""

        if year not in self._by_year:
            active = [t.text for t in self.terms if t.applies_to(year)]
            self._by_year[year] = _compile(active) if active else None
        return self._by_year[year]


@dataclass(frozen=True)
class Config:
    """Everything a run needs: the topics and the range of years."""

    topics: tuple[Topic, ...]
    start_year: int
    end_year: int

    @property
    def years(self) -> range:
        return range(self.start_year, self.end_year + 1)


def is_exact_case(term: str) -> bool:
    """True for terms written in capitals, such as ``AI``: these match capitals only."""

    letters = [c for c in term if c.isalpha()]
    return bool(letters) and all(c.isupper() for c in letters)


def term_to_regex(term: str) -> str:
    """Turn one term into a regular expression.

    Words are matched whole; spaces and hyphens between words are
    interchangeable; a trailing ``*`` matches any ending. Capitals are ignored,
    except in terms written entirely in capitals (``AI``), which only match
    capitals, so that ``AI`` does not also match the word "ai" in other text.
    """

    exact = is_exact_case(term)
    cleaned = term.strip() if exact else term.strip().lower()
    if not cleaned or cleaned == "*":
        raise ConfigError(f"Empty search term: {term!r}")
    wildcard = cleaned.endswith("*")
    words = re.split(r"[\s-]+", cleaned.rstrip("*").strip())
    body = r"[\s-]+".join(re.escape(word) for word in words)
    regex = rf"\b{body}\w*" if wildcard else rf"\b{body}\b"
    return f"(?-i:{regex})" if exact else regex


def _compile(texts: list[str]) -> re.Pattern[str]:
    return re.compile("|".join(f"(?:{term_to_regex(t)})" for t in texts), re.IGNORECASE)


def _parse_term(topic: str, item: Any) -> Term:
    """A term is a string, or a table such as ``{ term = "AI", from = 2010 }``."""

    if isinstance(item, str):
        return Term(item)
    if isinstance(item, dict) and isinstance(item.get("term"), str):
        unknown = set(item) - {"term", "from", "until"}
        if unknown:
            raise ConfigError(f"Topic {topic!r}: unknown setting(s) {sorted(unknown)}")
        start, end = item.get("from"), item.get("until")
        for value in (start, end):
            if value is not None and not isinstance(value, int):
                raise ConfigError(f"Topic {topic!r}: 'from' and 'until' must be years")
        if start is not None and end is not None and end < start:
            raise ConfigError(f"Topic {topic!r}: 'until' is before 'from' for {item['term']!r}")
        return Term(item["term"], start, end)
    raise ConfigError(
        f'Topic {topic!r}: each term must be text, or a table like {{ term = "AI", from = 2010 }}'
    )


def build_topic(name: str, terms: list[Any]) -> Topic:
    """Create a :class:`Topic` from its list of terms."""

    if not isinstance(terms, list) or not terms:
        raise ConfigError(f"Topic {name!r} needs a list of words or phrases")
    parsed = tuple(_parse_term(name, item) for item in terms)
    return Topic(name=name, terms=parsed, pattern=_compile([t.text for t in parsed]))


def config_from_dict(data: dict[str, Any], today: date | None = None) -> Config:
    """Validate a parsed topics file."""

    topics_table = data.get("topics")
    if not isinstance(topics_table, dict) or not topics_table:
        raise ConfigError("The file needs a [topics] section with at least one topic")
    topics = tuple(build_topic(name, terms) for name, terms in topics_table.items())

    years = data.get("years", {})
    current = (today or date.today()).year
    start = years.get("start", 1945)
    end = years.get("end", current)
    if not all(isinstance(y, int) for y in (start, end)):
        raise ConfigError("years.start and years.end must be whole numbers")
    if start < 1918:
        raise ConfigError("The data starts in 1918, so years.start must be 1918 or later")
    if end < start:
        raise ConfigError("years.end is before years.start")
    return Config(topics=topics, start_year=start, end_year=min(end, current))


def load_config(path: str | Path, today: date | None = None) -> Config:
    """Read and validate a topics TOML file."""

    try:
        with open(path, "rb") as handle:
            data = tomllib.load(handle)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError(f"Could not read {path}: {exc}") from exc
    return config_from_dict(data, today)
