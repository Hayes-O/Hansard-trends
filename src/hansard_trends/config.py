"""Load the topics file and turn each topic's terms into a regular expression."""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any


class ConfigError(ValueError):
    """The topics file is missing something or has a value of the wrong kind."""


@dataclass(frozen=True)
class Topic:
    """A named topic and the words or phrases that count as a mention of it."""

    name: str
    terms: tuple[str, ...]
    pattern: re.Pattern[str]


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


def build_topic(name: str, terms: list[str]) -> Topic:
    """Create a :class:`Topic`, compiling its terms into one pattern."""

    if not isinstance(terms, list) or not terms or not all(isinstance(t, str) for t in terms):
        raise ConfigError(f"Topic {name!r} needs a list of words or phrases")
    pattern = re.compile("|".join(f"(?:{term_to_regex(t)})" for t in terms), re.IGNORECASE)
    return Topic(name=name, terms=tuple(terms), pattern=pattern)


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
