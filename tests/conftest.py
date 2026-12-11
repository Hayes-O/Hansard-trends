"""Shared helpers: small made-up debate files written on the fly."""

from __future__ import annotations

from pathlib import Path

import pytest

from hansard_trends.config import config_from_dict

ROOT = Path(__file__).resolve().parents[1]


def write_day(
    directory: Path,
    day: str,
    speeches: list[tuple[str, str]],
    version: str = "a",
    heading: str = "Example Debate",
) -> Path:
    """Write a fake ParlParse file for ``day`` with (speaker, text) speeches."""

    parts = [
        '<?xml version="1.0" encoding="utf-8"?>',
        "<publicwhip>",
        f'<major-heading id="uk.org.publicwhip/debate/{day}{version}.1.0">'
        f"{heading}</major-heading>",
    ]
    for n, (speaker, text) in enumerate(speeches, start=2):
        parts.append(
            f'<speech id="uk.org.publicwhip/debate/{day}{version}.{n}.1" speakername="{speaker}">'
            f"<p>{text}</p></speech>"
        )
    parts.append("</publicwhip>")
    path = directory / f"debates{day}{version}.xml"
    path.write_text("\n".join(parts), encoding="utf-8")
    return path


@pytest.fixture
def config():
    return config_from_dict(
        {
            "years": {"start": 1945, "end": 2030},
            "topics": {
                "Housing": ["housing", "council house*"],
                "Climate": ["climate change", "net zero"],
            },
        }
    )


@pytest.fixture
def sample_dir() -> Path:
    return ROOT / "sample_data" / "debates"
