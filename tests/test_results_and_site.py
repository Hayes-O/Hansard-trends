import json

from hansard_trends.count import count_speeches
from hansard_trends.results import load_results, per_million, save_results
from hansard_trends.site import build_site, render_page, site_data
from tests.test_count import speech


def year_result(year, text, config):
    result = count_speeches(year, [speech(text)], config.topics)
    result.sitting_days = 1
    return result


def test_per_million():
    assert per_million(5, 1_000_000) == 5.0
    assert per_million(1, 3) == 333333.33
    assert per_million(3, 0) == 0.0


def test_saving_a_year_again_replaces_it(tmp_path, config):
    save_results(
        [year_result(1990, "Housing.", config), year_result(1991, "Housing.", config)], tmp_path
    )
    save_results([year_result(1990, "Housing housing housing.", config)], tmp_path)
    yearly, coverage, examples = load_results(tmp_path)
    housing = yearly[yearly["topic"] == "Housing"].set_index("year")
    assert list(coverage["year"]) == [1990, 1991]
    assert housing.at[1990, "mentions"] == 3
    assert housing.at[1991, "mentions"] == 1
    assert len(examples[examples["year"] == 1990]) == 1


def test_site_data_lines_up_years_and_topics(tmp_path, config):
    save_results(
        [year_result(1990, "Housing.", config), year_result(2000, "Net zero.", config)], tmp_path
    )
    data = site_data(*load_results(tmp_path), config=config)
    assert data["years"] == [1990, 2000]
    assert data["topics"]["Housing"]["mentions"] == [1, 0]
    assert data["topics"]["Climate"]["terms"] == ["climate change", "net zero"]
    assert data["coverage"]["sitting_days"] == [1, 1]
    assert list(data["topics"]["Housing"]["examples"]) == ["1990s"]


def test_page_embeds_data_safely(config):
    page = render_page({"years": [], "topics": {}, "coverage": {}, "x": "</script><b>"})
    assert "</script><b>" not in page
    assert "<\\/script>" in page


def test_build_site_writes_files(tmp_path, config):
    save_results([year_result(1990, "Housing.", config)], tmp_path / "results")
    index = build_site(tmp_path / "results", tmp_path / "docs", config)
    assert index.exists()
    assert json.loads((tmp_path / "docs" / "data.json").read_text())["years"] == [1990]
    assert (tmp_path / "docs" / ".nojekyll").exists()
