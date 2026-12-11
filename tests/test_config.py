from datetime import date

import pytest

from hansard_trends.config import ConfigError, config_from_dict, load_config, term_to_regex
from tests.conftest import ROOT


def test_shipped_topics_file_loads():
    cfg = load_config(ROOT / "config" / "topics.toml", today=date(2026, 6, 1))
    assert cfg.start_year == 1945
    assert cfg.end_year == 2026
    assert "Northern Ireland" in [t.name for t in cfg.topics]


@pytest.mark.parametrize(
    ("term", "text", "matches"),
    [
        ("housing", "Housing policy", True),
        ("housing", "warehousing", False),  # whole words only
        ("net zero", "a Net-Zero target", True),  # hyphen or space
        ("net zero", "net\nzero", True),
        ("immigra*", "immigrants arrived", True),
        ("immigra*", "emigration", False),
        ("nhs", "the N.H.S.", False),
        ("AI", "regulating AI safely", True),  # capitals: exact case
        ("AI", "the word ai in lower case", False),
        ("AI", "AIDS research", False),  # whole words only
        ("AI", "Ai Weiwei", False),
    ],
)
def test_term_matching(term, text, matches):
    import re

    assert bool(re.search(term_to_regex(term), text, re.IGNORECASE)) is matches


def test_terms_can_be_limited_to_years():
    from hansard_trends.config import build_topic

    topic = build_topic("AI", ["artificial intelligence", {"term": "AI", "from": 2010}])
    text = "Artificial intelligence and AI."
    assert len(topic.pattern_for(1965).findall(text)) == 1  # "AI" not counted yet
    assert len(topic.pattern_for(2015).findall(text)) == 2
    assert topic.labels == ["artificial intelligence", "AI (from 2010)"]


def test_topic_with_no_terms_in_a_year_counts_nothing():
    from hansard_trends.config import build_topic

    topic = build_topic("New", [{"term": "brexit", "from": 2012}, {"term": "eu", "until": 1990}])
    assert topic.pattern_for(2000) is None
    assert topic.labels == ["brexit (from 2012)", "eu (until 1990)"]


@pytest.mark.parametrize(
    "item",
    [
        {"term": "AI", "from": "2010"},
        {"term": "AI", "since": 2010},
        {"term": "AI", "from": 2010, "until": 2000},
        {"from": 2010},
        5,
    ],
)
def test_bad_term_tables_are_rejected(item):
    from hansard_trends.config import build_topic

    with pytest.raises(ConfigError):
        build_topic("X", [item])


def test_capital_terms_combine_with_ordinary_ones():
    from hansard_trends.config import build_topic

    topic = build_topic("AI", ["artificial intelligence", "AI"])
    text = "Artificial Intelligence and AI, but not ai or Ai."
    assert len(topic.pattern.findall(text)) == 2


def test_end_year_is_capped_at_this_year():
    cfg = config_from_dict({"topics": {"A": ["a"]}, "years": {"end": 2100}}, date(2026, 1, 1))
    assert cfg.end_year == 2026


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"topics": {}},
        {"topics": {"A": "not a list"}},
        {"topics": {"A": []}},
        {"topics": {"A": ["*"]}},
        {"topics": {"A": ["a"]}, "years": {"start": 1900}},
        {"topics": {"A": ["a"]}, "years": {"start": 2000, "end": 1990}},
    ],
)
def test_bad_config_is_rejected(data):
    with pytest.raises(ConfigError):
        config_from_dict(data, date(2026, 1, 1))
