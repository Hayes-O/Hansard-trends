# Hansard Trends

[![tests](../../actions/workflows/tests.yml/badge.svg)](../../actions/workflows/tests.yml)
[![update data and site](../../actions/workflows/update.yml/badge.svg)](../../actions/workflows/update.yml)

**How often has the House of Commons talked about housing, Europe, the NHS or Northern
Ireland since 1945?** This project reads every speech in the Commons record (Hansard),
year by year, counts how often chosen topics come up, and publishes the results as an
interactive website. The website link is in the *About* box of this repository.

![Hansard Trends chart: how often the Commons mentions each topic, 1945 to today](docs/screenshot.png)

The pipeline runs on GitHub Actions. Once a month it downloads the latest debates,
updates the counts and rebuilds the site, with no manual steps.

## What the site shows

- **Mentions over time:** a line for each topic, in mentions per million words spoken,
  or as the share of speeches that mention it. You can switch topics on and off, and
  show each year or a 3-year average. The average makes long trends easier to see;
  hovering always shows the year's actual figure, and the data files are never smoothed.
- **What was actually said:** real quotes for each topic and decade, with a link to the
  full debate, so every trend can be checked against the source.
- **How complete is the data:** sitting days, speeches and words found for each year, so
  gaps or unusual years are visible rather than hidden.

## How it works

```mermaid
flowchart LR
    T[config/topics.toml<br/>topics and their words] --> C
    R[(Hansard debate files<br/>one per sitting day)] -->|rsync, one year at a time| D[Download]
    D --> P[Read speeches<br/>latest version of each day]
    P --> C[Count mentions<br/>pick example quotes]
    C --> S[(results/*.csv<br/>small yearly tables)]
    S --> W[Build website<br/>docs/index.html]
    W --> G[GitHub Pages]
```

| Step | Module | Notes |
|---|---|---|
| Download | `fetch.py` | rsync, as the data's publishers ask; one year at a time; raw files deleted after counting |
| Read | `parse.py` | Streams each day's XML; if a day was published more than once, only the latest version is read |
| Count | `count.py` | Whole-word matching, ignoring capitals; keeps two example quotes per topic and year, chosen by a fixed rule |
| Save | `results.py` | Three small CSV files; re-counting a year replaces it, never duplicates it |
| Publish | `site.py` | One self-contained HTML page with the data inside; charts drawn by Plotly |
| Commands | `cli.py` | `update`, `count`, `site`, `demo` |

## Method

- **The data.** House of Commons main-chamber debates, one XML file per sitting day,
  from the [Parliament Parser](https://parser.theyworkforyou.com/hansard.html) project
  run by mySociety (the data behind TheyWorkForYou).
- **The start year.** Counts start in 1945. The data goes back further, but 1945 is a
  clear historical starting point and avoids the interwar years, which were added later.
- **Topics.** Each topic is a list of words and phrases in `config/topics.toml`:
  - Matching ignores capitals and treats spaces and hyphens alike. The exception is a
    term written entirely in capitals, such as `AI`: it only matches capitals, so it
    doesn't also count the word "ai" in other text.
  - A term can be limited to certain years, written as `{ term = "AI", from = 2010 }`
    (or `until = 1990`). "AI" is only counted from 2010, because in earlier debates it
    mostly meant artificial insemination. The website lists each topic's terms, including
    these limits.
  - A trailing `*` matches any ending, so `immigra*` matches immigration and immigrants.
- **Fair comparison.** Parliament sits for different lengths of time each year. So counts
  are shown as **mentions per million words spoken**, or as the **share of speeches**
  mentioning a topic, never as raw totals.
- **Examples.** Quotes are picked by a fixed rule (a hash of the speech ID), not by hand.
  They show typical uses of the words, including ones that turn out not to be about the
  topic at all.

## Run it yourself

### 1. The offline demo (any computer)

```bash
git clone <this repository>
cd hansard-trends
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
hansard-trends demo
```

Then open `output/demo/index.html` in a browser. The demo uses made-up debate files in
`sample_data/`; every speaker and speech in them is fictional.

### 2. The real data, on GitHub (no downloads on your computer)

1. Fork or copy this repository.
2. **Settings → Actions → General:** allow workflows to have *Read and write permissions*.
3. **Actions → update data and site → Run workflow**, with years such as `1945-1954`.
   Repeat for `1955-1964`, `1965-1974`, and so on up to the present. Each run adds its
   years to `results/` and rebuilds the site.
4. **Settings → Pages:** *Deploy from a branch*, branch `main`, folder `/docs`.

After that, the workflow keeps the site up to date by itself, on the 3rd of each month.

### 3. The real data, on your own computer (Linux or macOS)

This needs `rsync`, which Linux and macOS include, and a few hundred MB of free space
per year while it runs:

```bash
hansard-trends update --years 1990-1999    # download, count, save, delete raw files
hansard-trends site                        # rebuild docs/index.html
```

If you already have debate files, `hansard-trends count --input <folder>` counts them
without downloading anything.

### Changing the topics

Edit `config/topics.toml`, then re-count the years you want (`--years all` for
everything) and rebuild the site.

## Tests

```bash
pytest                 # 49 tests, all offline, using made-up files and a fake rsync
ruff check src tests
```

GitHub Actions runs them on Python 3.11 to 3.13 on every push. A second workflow scans
every push for secrets with [gitleaks](https://github.com/gitleaks/gitleaks).

## Limitations

- **Older text comes from scanned volumes** and contains typing errors, so the odd
  mention is missed. For common words like "housing" the effect is small. The coverage
  chart shows how much text was found each year.
- **Counting words measures attention, not opinion.** A spike in mentions of a topic
  doesn't say whether speakers were for or against anything.
- **Words change meaning.** "Ulster", "the Common Market" or "school" mean different
  things in different decades and contexts. Read the quotes before drawing conclusions.
- **Only the Commons main chamber** is counted, not the Lords, Westminster Hall or
  written answers.
- **Topic lists are choices.** Different words would give different lines. The words
  used for each topic are listed on the site and in `config/topics.toml`.

## Data, licence and credits

- **Hansard text:** contains Parliamentary information licensed under the
  [Open Parliament Licence v3.0](https://www.parliament.uk/site-information/copyright-parliament/open-parliament-licence/).
- **Debate files:** prepared by mySociety's
  [Parliament Parser](https://parser.theyworkforyou.com/) project. This tool downloads
  them with rsync, the method mySociety recommends for bulk use, and only when a year
  needs updating.
- **What's in this repository:** only small yearly counts and short quotes. The raw
  files are never committed.
- **Code:** MIT licence. See [LICENSE](LICENSE).

## How this was built

I designed the project, chose the questions, data source and methods, and directed the
build. The code was written with an AI assistant (Claude); I reviewed, tested and
understand all of it, and the design decisions are mine.
