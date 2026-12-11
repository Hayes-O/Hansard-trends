"""Download a year of Commons debate files with rsync.

mySociety asks bulk users to fetch the Parliament Parser data with rsync rather
than by crawling their website, so this module only ever calls rsync. rsync is
part of Linux and macOS, and of the GitHub Actions runners this project uses.
"""

from __future__ import annotations

import logging
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

logger = logging.getLogger(__name__)

RSYNC_SOURCE = "data.theyworkforyou.com::parldata/scrapedxml/debates/"

Runner = Callable[..., subprocess.CompletedProcess]


class FetchError(RuntimeError):
    """rsync is missing or the download failed."""


def rsync_command(year: int, destination: Path) -> list[str]:
    """The rsync command that copies one year's debate files into ``destination``."""

    return [
        "rsync",
        "-az",
        "--exclude",
        ".svn",
        "--exclude",
        "tmp/",
        f"{RSYNC_SOURCE}debates{year}-*",
        f"{destination}/",
    ]


def fetch_year(
    year: int,
    destination: Path,
    runner: Runner | None = None,
    which: Callable[[str], str | None] | None = None,
) -> list[Path]:
    """Download (or update) one year's files and return their paths.

    rsync only transfers files that are new or changed, so running this again
    for the same year is cheap.
    """

    runner = runner or subprocess.run
    which = which or shutil.which
    if which("rsync") is None:
        raise FetchError(
            "rsync is not installed. It comes with Linux and macOS; on Windows, run the "
            "download on GitHub Actions instead (see README)."
        )
    destination.mkdir(parents=True, exist_ok=True)
    command = rsync_command(year, destination)
    logger.info("Downloading %d: %s", year, " ".join(command))
    completed = runner(command, capture_output=True, text=True)
    if completed.returncode not in (0, 23):  # 23: some files missing, e.g. no sittings yet
        raise FetchError(
            f"rsync failed for {year} (exit {completed.returncode}): "
            f"{completed.stderr.strip()[:500]}"
        )
    files = sorted(destination.glob(f"debates{year}-*.xml"))
    logger.info("%d: %d files", year, len(files))
    return files


def remove_year(year: int, directory: Path) -> int:
    """Delete one year's raw files once they have been counted. Returns the number removed."""

    removed = 0
    for path in directory.glob(f"debates{year}-*.xml"):
        path.unlink()
        removed += 1
    return removed
