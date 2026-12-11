from datetime import date
from pathlib import Path

import pytest

from hansard_trends.parse import day_file_from_path, latest_versions, read_speeches
from tests.conftest import write_day


def test_filename_is_read():
    d = day_file_from_path(Path("debates1950-03-01b.xml"))
    assert (d.day, d.version) == (date(1950, 3, 1), "b")
    assert day_file_from_path(Path("lords1950-03-01a.xml")) is None
    assert day_file_from_path(Path("debates1950-02-30a.xml")) is None  # not a real date


def test_only_latest_version_of_each_day_is_kept():
    paths = [
        Path(p)
        for p in (
            "debates2001-01-10a.xml",
            "debates2001-01-10c.xml",
            "debates2001-01-10b.xml",
            "debates2001-01-09a.xml",
            "notes.txt",
        )
    ]
    kept = latest_versions(paths)
    assert [(k.day.day, k.version) for k in kept] == [(9, "a"), (10, "c")]


def test_speeches_carry_heading_speaker_and_link(tmp_path):
    path = write_day(
        tmp_path,
        "1999-05-04",
        [("Mr. Avery Example", "We need  more\nhousing.")],
        heading="Housing",
    )
    [speech] = read_speeches(latest_versions([path])[0])
    assert speech.speaker == "Mr. Avery Example"
    assert speech.heading == "Housing"
    assert speech.text == "We need more housing."
    assert speech.url == "https://www.theyworkforyou.com/debates/?id=1999-05-04a.2.1"


def test_nested_markup_inside_paragraphs_is_kept_as_text(tmp_path):
    path = write_day(tmp_path, "1999-05-04", [("A", "The <i>net</i> zero <b>plan</b>.")])
    [speech] = read_speeches(latest_versions([path])[0])
    assert speech.text == "The net zero plan ."


def test_broken_file_raises(tmp_path):
    import xml.etree.ElementTree as ET

    path = tmp_path / "debates1999-05-04a.xml"
    path.write_text("<publicwhip><speech>unclosed", encoding="utf-8")
    with pytest.raises(ET.ParseError):
        list(read_speeches(latest_versions([path])[0]))


def test_sample_files_parse(sample_dir):
    files = latest_versions(sample_dir.glob("*.xml"))
    assert len(files) == 12  # 13 files, one day published twice
    assert all(list(read_speeches(f)) for f in files)
