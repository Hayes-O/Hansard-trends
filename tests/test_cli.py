import json
from datetime import date

import pytest

from hansard_trends import cli
from hansard_trends.config import ConfigError, config_from_dict
from tests.conftest import write_day

CFG = config_from_dict(
    {"years": {"start": 1945, "end": 2026}, "topics": {"A": ["a"]}}, date(2026, 6, 1)
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1945-1947", [1945, 1946, 1947]),
        ("2001", [2001]),
        ("recent", [2025, 2026]),
        ("1940-1946", [1945, 1946]),
    ],
)
def test_parse_years(text, expected):
    assert cli.parse_years(text, CFG, today=date(2026, 6, 1)) == expected


@pytest.mark.parametrize("text", ["1900-1910", "soon", "19x5-1950"])
def test_bad_years(text):
    with pytest.raises(ConfigError):
        cli.parse_years(text, CFG, today=date(2026, 6, 1))


def test_demo_builds_site_offline(tmp_path, sample_dir):
    out = tmp_path / "demo"
    assert cli.main(["demo", "--out", str(out), "--sample-dir", str(sample_dir)]) == 0
    data = json.loads((out / "data.json").read_text())
    assert data["years"] == [1950, 1965, 1980, 1995, 2010, 2022]
    assert sum(data["coverage"]["sitting_days"]) == 12
    examples = [e for t in data["topics"].values() for d in t["examples"].values() for e in d]
    assert examples and all(e["url"] == "" for e in examples)  # made-up data links nowhere


def test_count_then_site(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    write_day(raw, "1990-02-01", [("A", "Housing and more housing.")])
    results = tmp_path / "results"
    assert cli.main(["count", "--input", str(raw), "--results", str(results)]) == 0
    assert cli.main(["site", "--results", str(results), "--out", str(tmp_path / "docs")]) == 0
    data = json.loads((tmp_path / "docs" / "data.json").read_text())
    assert data["topics"]["Housing"]["mentions"] == [2]


def test_count_with_no_files_fails(tmp_path):
    assert cli.main(["count", "--input", str(tmp_path)]) == 1


def test_update_without_rsync_reports_error(tmp_path, monkeypatch):
    monkeypatch.setattr("hansard_trends.fetch.shutil.which", lambda _: None)
    code = cli.main(
        [
            "update",
            "--years",
            "2001",
            "--data-dir",
            str(tmp_path / "d"),
            "--results",
            str(tmp_path / "r"),
        ]
    )
    assert code == 2
