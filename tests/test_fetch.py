import subprocess
from pathlib import Path

import pytest

from hansard_trends.fetch import FetchError, fetch_year, remove_year, rsync_command


def test_rsync_command_targets_one_year(tmp_path):
    command = rsync_command(1966, tmp_path)
    assert command[0] == "rsync"
    assert "data.theyworkforyou.com::parldata/scrapedxml/debates/debates1966-*" in command
    assert command[-1] == f"{tmp_path}/"


def test_fetch_runs_rsync_and_lists_files(tmp_path):
    calls = []

    def fake_rsync(command, **kwargs):
        calls.append(command)
        for day in ("1966-01-25a", "1966-01-26a"):
            (tmp_path / f"debates{day}.xml").write_text("<publicwhip/>", encoding="utf-8")
        (tmp_path / "debates1967-01-10a.xml").write_text("<publicwhip/>", encoding="utf-8")
        return subprocess.CompletedProcess(command, 0, "", "")

    files = fetch_year(1966, tmp_path, runner=fake_rsync, which=lambda _: "/usr/bin/rsync")
    assert len(calls) == 1
    assert [f.name for f in files] == ["debates1966-01-25a.xml", "debates1966-01-26a.xml"]


def test_missing_rsync_gives_a_clear_error(tmp_path):
    with pytest.raises(FetchError, match="rsync is not installed"):
        fetch_year(1966, tmp_path, which=lambda _: None)


def test_failed_rsync_raises(tmp_path):
    def failing(command, **kwargs):
        return subprocess.CompletedProcess(command, 10, "", "connection refused")

    with pytest.raises(FetchError, match="connection refused"):
        fetch_year(1966, tmp_path, runner=failing, which=lambda _: "rsync")


def test_remove_year_only_removes_that_year(tmp_path):
    for name in ("debates1966-01-25a.xml", "debates1967-01-25a.xml"):
        (tmp_path / name).write_text("x", encoding="utf-8")
    assert remove_year(1966, Path(tmp_path)) == 1
    assert [p.name for p in tmp_path.iterdir()] == ["debates1967-01-25a.xml"]
