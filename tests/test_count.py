import re
from datetime import date

from hansard_trends.count import count_speeches, count_words, count_year, make_snippet
from hansard_trends.parse import Speech, latest_versions
from tests.conftest import write_day


def speech(text, n=1):
    return Speech(
        date(2001, 1, 1), f"uk.org.publicwhip/debate/2001-01-01a.{n}.1", "Speaker", "Heading", text
    )


def test_count_words():
    assert count_words("The Member's point, well-made.") == 4


def test_mentions_and_speeches_are_counted(config):
    result = count_speeches(
        2001,
        [
            speech("Housing, housing and council houses.", 1),
            speech("Nothing here.", 2),
            speech("Climate change and net-zero.", 3),
        ],
        config.topics,
    )
    assert result.speeches == 3
    assert result.topics["Housing"].mentions == 3
    assert result.topics["Housing"].speeches_mentioning == 1
    assert result.topics["Climate"].mentions == 2


def test_examples_are_limited_and_stable(config):
    speeches = [speech(f"Point {n} about housing.", n) for n in range(10)]
    first = count_speeches(2001, speeches, config.topics)
    again = count_speeches(2001, list(reversed(speeches)), config.topics)
    assert len(first.examples["Housing"]) == 2
    assert [e.url for e in first.examples["Housing"]] == [e.url for e in again.examples["Housing"]]


def test_snippet_is_the_matching_sentence():
    text = "First sentence. The housing list is long. Last sentence."
    match = re.search("housing", text)
    assert make_snippet(text, match) == "The housing list is long."


def test_long_snippet_is_cut_around_the_match():
    words = [f"w{i}" for i in range(100)]
    words[60] = "housing"
    text = " ".join(words)
    snippet = make_snippet(text, re.search("housing", text), max_words=10)
    assert "housing" in snippet
    assert snippet.startswith("… ") and snippet.endswith(" …")
    assert len(snippet.replace("…", "").split()) == 10


def test_count_year_reads_files_and_skips_broken_ones(tmp_path, config):
    write_day(tmp_path, "2001-01-10", [("A", "Housing.")], version="a")
    write_day(tmp_path, "2001-01-10", [("A", "Housing. Housing.")], version="b")  # newer
    write_day(tmp_path, "2001-01-11", [("B", "Climate change.")])
    (tmp_path / "debates2001-01-12a.xml").write_text("<publicwhip><speech>", encoding="utf-8")
    write_day(tmp_path, "2002-01-10", [("C", "Housing.")])  # another year: ignored
    result = count_year(2001, latest_versions(tmp_path.glob("*.xml")), config.topics)
    assert result.sitting_days == 2
    assert result.unreadable_files == 1
    assert result.topics["Housing"].mentions == 2  # from version b only
    assert result.topics["Climate"].mentions == 1


def test_year_limited_term_is_only_counted_in_its_years():
    from hansard_trends.config import build_topic

    topic = build_topic("AI", ["artificial intelligence", {"term": "AI", "from": 2010}])
    early = count_speeches(1965, [speech("AI for cattle.")], [topic])
    late = count_speeches(2020, [speech("AI for chatbots.")], [topic])
    assert early.topics["AI"].mentions == 0
    assert early.examples["AI"] == []
    assert late.topics["AI"].mentions == 1
