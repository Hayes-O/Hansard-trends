"""Read ParlParse debate XML files (one file per sitting day).

The files are published by mySociety's Parliament Parser project. Each holds a
day's House of Commons debates as ``<speech>`` elements, each with an ``id``,
a ``speakername`` and one or more ``<p>`` paragraphs. Headings for each debate
appear as ``<major-heading>`` and ``<minor-heading>`` elements before the
speeches they introduce.

A day is sometimes published more than once (``debates2001-01-10a.xml``, then a
corrected ``...b.xml``). Only the latest version of each day is read, so nothing
is counted twice.
"""

from __future__ import annotations

import logging
import re
import xml.etree.ElementTree as ET
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path

logger = logging.getLogger(__name__)

FILENAME_PATTERN = re.compile(r"^debates(\d{4})-(\d{2})-(\d{2})([a-z]?)\.xml$")
SPEECH_ID_PATTERN = re.compile(r"/debate/(.+)$")
TWFY_DEBATE_URL = "https://www.theyworkforyou.com/debates/?id={}"


@dataclass(frozen=True)
class DayFile:
    """One debate file: the sitting day it covers and its version letter."""

    path: Path
    day: date
    version: str


@dataclass(frozen=True)
class Speech:
    """One speech, with the debate heading it falls under."""

    day: date
    speech_id: str
    speaker: str
    heading: str
    text: str

    @property
    def url(self) -> str:
        """Link to this speech on TheyWorkForYou."""

        match = SPEECH_ID_PATTERN.search(self.speech_id)
        return TWFY_DEBATE_URL.format(match.group(1)) if match else ""


def day_file_from_path(path: Path) -> DayFile | None:
    """Return the day and version of a debate file, or ``None`` if it is not one."""

    match = FILENAME_PATTERN.match(path.name)
    if not match:
        return None
    year, month, day, version = match.groups()
    try:
        return DayFile(path, date(int(year), int(month), int(day)), version)
    except ValueError:
        return None


def latest_versions(paths: Iterable[Path]) -> list[DayFile]:
    """Keep only the newest version of each sitting day, sorted by date."""

    newest: dict[date, DayFile] = {}
    for path in paths:
        day_file = day_file_from_path(Path(path))
        if day_file is None:
            continue
        current = newest.get(day_file.day)
        if current is None or day_file.version > current.version:
            newest[day_file.day] = day_file
    return [newest[d] for d in sorted(newest)]


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def read_speeches(day_file: DayFile) -> Iterator[Speech]:
    """Yield the speeches in one day's file, reading it piece by piece.

    Raises ``ET.ParseError`` if the file is not valid XML.
    """

    heading = ""
    for _, element in ET.iterparse(day_file.path, events=("end",)):
        tag = element.tag
        if tag in ("major-heading", "minor-heading"):
            heading = _clean("".join(element.itertext()))
            element.clear()
        elif tag == "speech":
            text = _clean(" ".join(element.itertext()))
            if text:
                yield Speech(
                    day=day_file.day,
                    speech_id=element.get("id", ""),
                    speaker=_clean(element.get("speakername", "")),
                    heading=heading,
                    text=text,
                )
            element.clear()
