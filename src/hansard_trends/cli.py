"""Command-line interface.

Examples::

    hansard-trends demo                        # offline, on the made-up sample files
    hansard-trends update --years 1945-1964    # download, count and save (needs rsync)
    hansard-trends update --years recent       # this year and last year
    hansard-trends count --input data/debates  # count files you already have
    hansard-trends site                        # rebuild the website in docs/
"""

from __future__ import annotations

import argparse
import logging
import sys
import tempfile
from datetime import date
from pathlib import Path

from .config import Config, ConfigError, load_config
from .count import count_year
from .fetch import FetchError, fetch_year, remove_year
from .parse import latest_versions
from .results import save_results
from .site import build_site

logger = logging.getLogger("hansard_trends")

PACKAGE_ROOT = Path(__file__).resolve().parents[2]
SAMPLE_DIR = PACKAGE_ROOT / "sample_data" / "debates"


def default_config() -> str:
    """``config/topics.toml`` in the current folder, or else the project's own copy."""

    local = Path("config") / "topics.toml"
    return str(local if local.exists() else PACKAGE_ROOT / "config" / "topics.toml")


def parse_years(text: str | None, config: Config, today: date | None = None) -> list[int]:
    """Turn ``1945-1964``, ``2001``, ``recent`` or ``all`` into a list of years.

    Years are limited to the range set in the config file.
    """

    current = (today or date.today()).year
    if not text or text == "all":
        wanted = list(config.years)
    elif text == "recent":
        wanted = [current - 1, current]
    elif "-" in text:
        first, _, last = text.partition("-")
        try:
            wanted = list(range(int(first), int(last) + 1))
        except ValueError as exc:
            raise ConfigError(f"Could not read years {text!r}; use e.g. 1945-1964") from exc
    else:
        try:
            wanted = [int(text)]
        except ValueError as exc:
            raise ConfigError(f"Could not read year {text!r}") from exc
    years = [y for y in wanted if config.start_year <= y <= config.end_year]
    if not years:
        raise ConfigError(f"No years in {text!r} fall within {config.start_year}-{config.end_year}")
    return years


def _setup_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def cmd_update(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    data_dir = Path(args.data_dir)
    for year in parse_years(args.years, config):
        files = fetch_year(year, data_dir)
        result = count_year(year, latest_versions(files), config.topics)
        save_results([result], Path(args.results))  # saved year by year, so a stop loses little
        if not args.keep_raw:
            remove_year(year, data_dir)
    return 0


def cmd_count(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    day_files = latest_versions(Path(args.input).glob("debates*.xml"))
    if not day_files:
        logger.error("No debate files (debatesYYYY-MM-DD*.xml) found in %s", args.input)
        return 1
    found = sorted({d.day.year for d in day_files})
    wanted = set(parse_years(args.years, config)) if args.years else set(found)
    results = [count_year(y, day_files, config.topics) for y in found if y in wanted]
    save_results(results, Path(args.results))
    return 0


def cmd_site(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    index = build_site(Path(args.results), Path(args.out), config)
    logger.info("Open %s in a browser to see the site", index)
    return 0


def cmd_demo(args: argparse.Namespace) -> int:
    """Count the made-up sample files and build a site from them, all offline."""

    config = load_config(args.config)
    day_files = latest_versions(Path(args.sample_dir).glob("debates*.xml"))
    years = sorted({d.day.year for d in day_files})
    with tempfile.TemporaryDirectory() as tmp:
        results_dir = Path(tmp)
        results = [count_year(y, day_files, config.topics) for y in years]
        for result in results:  # the sample speeches are made up, so link to nothing
            for examples in result.examples.values():
                for example in examples:
                    example.url = ""
        save_results(results, results_dir)
        index = build_site(results_dir, Path(args.out), config, title="Hansard Trends (demo data)")
    logger.info("Open %s in a browser to see the demo site", index)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hansard-trends",
        description="Track how often the House of Commons discusses topics over time.",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="show debug logging")
    parser.add_argument("--config", default=default_config(), help="topics file (TOML)")
    sub = parser.add_subparsers(dest="command", required=True)

    update = sub.add_parser("update", help="download, count and save years (needs rsync)")
    update.add_argument("--years", default="recent", help="e.g. 1945-1964, 2001, recent or all")
    update.add_argument("--data-dir", default="data/debates", help="where raw files go")
    update.add_argument("--results", default="results", help="folder for the CSV results")
    update.add_argument("--keep-raw", action="store_true", help="keep raw files after counting")
    update.set_defaults(func=cmd_update)

    count = sub.add_parser("count", help="count debate files you already have")
    count.add_argument("--input", required=True, help="folder of debatesYYYY-MM-DD*.xml files")
    count.add_argument("--years", help="only these years, e.g. 1990-1999")
    count.add_argument("--results", default="results")
    count.set_defaults(func=cmd_count)

    site = sub.add_parser("site", help="build the website from the results")
    site.add_argument("--results", default="results")
    site.add_argument("--out", default="docs", help="output folder (GitHub Pages uses docs/)")
    site.set_defaults(func=cmd_site)

    demo = sub.add_parser("demo", help="build a site from the made-up sample files, offline")
    demo.add_argument("--out", default="output/demo")
    demo.add_argument("--sample-dir", default=str(SAMPLE_DIR))
    demo.set_defaults(func=cmd_demo)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    _setup_logging(args.verbose)
    try:
        return args.func(args)
    except (ConfigError, FetchError) as exc:
        logger.error("%s", exc)
        return 2


if __name__ == "__main__":
    sys.exit(main())
