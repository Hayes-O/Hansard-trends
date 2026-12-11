"""Save yearly counts to small CSV files that are kept in the repository.

Three files live in ``results/``:

* ``yearly.csv``: one row per year and topic (mentions, speeches mentioning it,
  mentions per million words);
* ``coverage.csv``: one row per year (sitting days, speeches, words, unreadable
  files), so gaps in the data are visible;
* ``examples.csv``: a few quoted sentences per topic and year, with links.

Saving a year replaces that year's rows, so re-running a year never duplicates it.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

import pandas as pd

from .count import YearResult

YEARLY_COLUMNS = ["year", "topic", "mentions", "speeches_mentioning", "per_million_words"]
COVERAGE_COLUMNS = ["year", "sitting_days", "speeches", "words", "unreadable_files"]
EXAMPLE_COLUMNS = ["year", "topic", "date", "speaker", "heading", "snippet", "url", "rank"]


def per_million(mentions: int, words: int) -> float:
    """Mentions per million words, rounded to 2 decimal places (0 if no words)."""

    return round(mentions / words * 1_000_000, 2) if words else 0.0


def result_frames(results: Iterable[YearResult]) -> tuple[pd.DataFrame, ...]:
    """Turn year results into the three tables."""

    yearly, coverage, examples = [], [], []
    for r in results:
        coverage.append([r.year, r.sitting_days, r.speeches, r.words, r.unreadable_files])
        for topic, counts in r.topics.items():
            yearly.append(
                [
                    r.year,
                    topic,
                    counts.mentions,
                    counts.speeches_mentioning,
                    per_million(counts.mentions, r.words),
                ]
            )
        for topic_examples in r.examples.values():
            for e in topic_examples:
                examples.append(
                    [e.year, e.topic, e.date, e.speaker, e.heading, e.snippet, e.url, e.rank]
                )
    return (
        pd.DataFrame(yearly, columns=YEARLY_COLUMNS),
        pd.DataFrame(coverage, columns=COVERAGE_COLUMNS),
        pd.DataFrame(examples, columns=EXAMPLE_COLUMNS),
    )


def save_results(results: Iterable[YearResult], directory: Path) -> None:
    """Add these years to the CSV files, replacing any earlier rows for the same years."""

    results = list(results)
    if not results:
        return
    directory.mkdir(parents=True, exist_ok=True)
    years = {r.year for r in results}
    old_tables = load_results(directory)
    new_tables = result_frames(results)
    specs = (
        ("yearly.csv", YEARLY_COLUMNS, ["year", "topic"]),
        ("coverage.csv", COVERAGE_COLUMNS, ["year"]),
        ("examples.csv", EXAMPLE_COLUMNS, ["year", "topic", "rank"]),
    )
    for (name, columns, sort), old, new in zip(specs, old_tables, new_tables, strict=True):
        kept = old[~old["year"].astype(int).isin(years)] if not old.empty else old
        parts = [frame for frame in (kept, new) if not frame.empty]
        merged = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=columns)
        merged = merged[columns].sort_values(sort).reset_index(drop=True)
        merged.to_csv(directory / name, index=False)


def load_results(directory: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Read the three CSV files (empty tables if they do not exist yet)."""

    def read(name: str, columns: list[str]) -> pd.DataFrame:
        path = directory / name
        if not path.exists():
            return pd.DataFrame(columns=columns)
        return pd.read_csv(path, dtype={"date": str}, keep_default_na=False)

    return (
        read("yearly.csv", YEARLY_COLUMNS),
        read("coverage.csv", COVERAGE_COLUMNS),
        read("examples.csv", EXAMPLE_COLUMNS),
    )
