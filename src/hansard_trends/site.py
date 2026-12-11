"""Build the static website (for GitHub Pages) from the results CSV files.

The site is one HTML page with the data embedded in it, so it works both on
GitHub Pages and when opened straight from disk. Charts are drawn in the
browser by Plotly, loaded from a public CDN.
"""

from __future__ import annotations

import json
import logging
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

from .config import Config
from .results import load_results

logger = logging.getLogger(__name__)

EXAMPLES_PER_DECADE = 4
TEMPLATE = Path(__file__).with_name("site_template.html")


def site_data(
    yearly: pd.DataFrame,
    coverage: pd.DataFrame,
    examples: pd.DataFrame,
    config: Config | None = None,
    generated: date | None = None,
) -> dict[str, Any]:
    """Collect everything the page shows into one JSON-ready dictionary."""

    years = sorted(int(y) for y in coverage["year"].unique()) if not coverage.empty else []
    coverage = coverage.assign(year=coverage["year"].astype(int)).set_index("year")
    yearly = yearly.assign(year=yearly["year"].astype(int))

    terms = {t.name: list(t.terms) for t in config.topics} if config else {}
    topic_names = list(terms) or sorted(yearly["topic"].unique())

    topics: dict[str, Any] = {}
    for name in topic_names:
        rows = yearly[yearly["topic"] == name].set_index("year")
        topics[name] = {
            "terms": terms.get(name, []),
            "per_million_words": [
                float(rows.at[y, "per_million_words"]) if y in rows.index else None for y in years
            ],
            "mentions": [int(rows.at[y, "mentions"]) if y in rows.index else None for y in years],
            "speeches_mentioning": [
                int(rows.at[y, "speeches_mentioning"]) if y in rows.index else None for y in years
            ],
            "examples": _examples_by_decade(examples, name),
        }

    def column(name: str) -> list[int]:
        return [int(coverage.at[y, name]) for y in years]

    return {
        "generated": (generated or date.today()).isoformat(),
        "years": years,
        "topics": topics,
        "coverage": {
            "sitting_days": column("sitting_days") if years else [],
            "speeches": column("speeches") if years else [],
            "words": column("words") if years else [],
            "unreadable_files": column("unreadable_files") if years else [],
        },
    }


def _examples_by_decade(examples: pd.DataFrame, topic: str) -> dict[str, list[dict[str, str]]]:
    if examples.empty:
        return {}
    rows = examples[examples["topic"] == topic].copy()
    if rows.empty:
        return {}
    rows["decade"] = (rows["year"].astype(int) // 10 * 10).astype(str) + "s"
    result: dict[str, list[dict[str, str]]] = {}
    for decade, group in rows.groupby("decade"):
        chosen = group.sort_values("rank").head(EXAMPLES_PER_DECADE).sort_values("date")
        result[str(decade)] = [
            {
                "date": str(r.date),
                "speaker": str(r.speaker),
                "heading": str(r.heading),
                "snippet": str(r.snippet),
                "url": str(r.url),
            }
            for r in chosen.itertuples()
        ]
    return result


def render_page(data: dict[str, Any], title: str = "Hansard Trends") -> str:
    """Fill the HTML template with the data."""

    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    page = TEMPLATE.read_text(encoding="utf-8")
    return page.replace("{{TITLE}}", title).replace("{{DATA}}", payload)


def build_site(
    results_dir: Path, out_dir: Path, config: Config | None = None, title: str = "Hansard Trends"
) -> Path:
    """Write ``index.html`` (and ``data.json`` for anyone who wants the numbers)."""

    yearly, coverage, examples = load_results(results_dir)
    data = site_data(yearly, coverage, examples, config)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "data.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
    index = out_dir / "index.html"
    index.write_text(render_page(data, title), encoding="utf-8")
    (out_dir / ".nojekyll").write_text("", encoding="utf-8")  # serve files exactly as written
    logger.info("Wrote %s (%d years, %d topics)", index, len(data["years"]), len(data["topics"]))
    return index
