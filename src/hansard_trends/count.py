"""Count topic mentions in a year's debates and keep a few example quotes.

Counts are facts about the text: how many times a topic's terms appear, and in
how many speeches. Comparisons between years use mentions per million words
spoken, because Parliament sat for different lengths of time each year.
"""

from __future__ import annotations

import hashlib
import logging
import re
import xml.etree.ElementTree as ET
from collections.abc import Iterable
from dataclasses import dataclass, field

from .config import Topic
from .parse import DayFile, Speech, read_speeches

logger = logging.getLogger(__name__)

WORD_PATTERN = re.compile(r"\b[\w'’-]+\b")
SNIPPET_WORDS = 40
EXAMPLES_PER_TOPIC_YEAR = 2


@dataclass
class TopicCount:
    """Mentions of one topic in one year."""

    mentions: int = 0
    speeches_mentioning: int = 0


@dataclass
class Example:
    """A quoted sentence showing a topic being discussed."""

    year: int
    topic: str
    date: str
    speaker: str
    heading: str
    snippet: str
    url: str
    rank: str  # stable ordering key, so the same examples are chosen on every run


@dataclass
class YearResult:
    """Everything counted for one year."""

    year: int
    sitting_days: int = 0
    speeches: int = 0
    words: int = 0
    unreadable_files: int = 0
    topics: dict[str, TopicCount] = field(default_factory=dict)
    examples: dict[str, list[Example]] = field(default_factory=dict)


def count_words(text: str) -> int:
    """Number of words in a piece of text."""

    return len(WORD_PATTERN.findall(text))


def make_snippet(text: str, match: re.Match[str], max_words: int = SNIPPET_WORDS) -> str:
    """The sentence around a match, cut to about ``max_words`` words."""

    start = max(text.rfind(". ", 0, match.start()) + 2, 0)
    if start == 1:  # no full stop before the match
        start = 0
    end = text.find(". ", match.end())
    end = len(text) if end == -1 else end + 1
    sentence = text[start:end].strip()
    words = sentence.split()
    if len(words) <= max_words:
        return sentence
    # Centre the cut on the matched words.
    position = len(text[start : match.start()].split())
    first = max(0, min(position - max_words // 2, len(words) - max_words))
    cut = " ".join(words[first : first + max_words])
    return ("… " if first > 0 else "") + cut + (" …" if first + max_words < len(words) else "")


def _rank(speech: Speech, topic: str) -> str:
    return hashlib.sha256(f"{speech.speech_id}|{topic}".encode()).hexdigest()


def _keep_example(examples: list[Example], candidate: Example, limit: int) -> None:
    """Keep the ``limit`` examples with the lowest rank (a stable, even spread)."""

    examples.append(candidate)
    examples.sort(key=lambda e: e.rank)
    del examples[limit:]


def count_speeches(
    year: int,
    speeches: Iterable[Speech],
    topics: Iterable[Topic],
    result: YearResult | None = None,
    examples_per_topic: int = EXAMPLES_PER_TOPIC_YEAR,
) -> YearResult:
    """Add a stream of speeches to a year's counts."""

    topics = list(topics)
    result = result or YearResult(year=year)
    for topic in topics:
        result.topics.setdefault(topic.name, TopicCount())
        result.examples.setdefault(topic.name, [])
    patterns = [(topic, topic.pattern_for(year)) for topic in topics]
    for speech in speeches:
        result.speeches += 1
        result.words += count_words(speech.text)
        for topic, pattern in patterns:
            if pattern is None:  # none of this topic's terms apply in this year
                continue
            matches = list(pattern.finditer(speech.text))
            if not matches:
                continue
            counts = result.topics[topic.name]
            counts.mentions += len(matches)
            counts.speeches_mentioning += 1
            candidate = Example(
                year=year,
                topic=topic.name,
                date=speech.day.isoformat(),
                speaker=speech.speaker,
                heading=speech.heading,
                snippet=make_snippet(speech.text, matches[0]),
                url=speech.url,
                rank=_rank(speech, topic.name),
            )
            _keep_example(result.examples[topic.name], candidate, examples_per_topic)
    return result


def count_year(year: int, day_files: Iterable[DayFile], topics: Iterable[Topic]) -> YearResult:
    """Count every sitting day of one year."""

    topics = list(topics)
    result = YearResult(year=year)
    for day_file in day_files:
        if day_file.day.year != year:
            continue
        try:
            # Read the whole day first, so a broken file adds nothing at all.
            speeches = list(read_speeches(day_file))
        except ET.ParseError as exc:
            result.unreadable_files += 1
            logger.warning("Could not read %s: %s", day_file.path.name, exc)
            continue
        count_speeches(year, speeches, topics, result)
        result.sitting_days += 1
    logger.info(
        "%d: %d sitting days, %d speeches, %s words",
        year,
        result.sitting_days,
        result.speeches,
        f"{result.words:,}",
    )
    return result
