#!/usr/bin/env python3
"""Updates the profile README twice a day (called from the GitHub Actions workflow).

What it does:
  1. Year countdown  - draws dist/year-countdown*.svg (light + dark). It is computed
                       from the current date, so on Jan 1 it switches to the next
                       year by itself, no manual work needed.
  2. Holiday of the day - Wikipedia "On this day" feed (free, no API key).
  3. Word of the day    - today's Wiktionary "Word of the day" page (free, no API key),
                          with a small built-in word list as a fallback.

Only the Python standard library is used. If an API is down, the matching block
of the README is left as it was, so the workflow never breaks because of it.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime
from html import unescape
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
DIST = ROOT / "dist"

# ---- settings ---------------------------------------------------------------
TIMEZONE = "Europe/Tallinn"      # the "day" is counted in this timezone
HOLIDAY_LANG = "en"              # Wikipedia language for holidays: "en", "ru", ...
MAX_HOLIDAYS = 3                 # how many holidays to show
REPO = os.environ.get("GITHUB_REPOSITORY", "nekit00/nekit00")
USER_AGENT = f"profile-readme-updater/1.0 (https://github.com/{REPO})"

# Used only if the Wiktionary feed is unavailable.
FALLBACK_WORDS = [
    ("serendipity", "finding something good without looking for it"),
    ("ephemeral", "lasting for a very short time"),
    ("petrichor", "the pleasant smell of rain on dry ground"),
    ("luminous", "full of or giving off light"),
    ("sonder", "realizing that everyone has a life as complex as your own"),
    ("halcyon", "calm, peaceful and happy"),
    ("limerence", "the state of being infatuated with another person"),
    ("solitude", "the state of being alone, in a pleasant way"),
    ("eloquent", "fluent and persuasive in speaking or writing"),
    ("mellifluous", "sweet and smooth to hear"),
    ("resilience", "the ability to recover quickly from difficulties"),
    ("wanderlust", "a strong desire to travel"),
    ("ineffable", "too great to be expressed in words"),
    ("quixotic", "idealistic and unrealistic about practical matters"),
    ("zenith", "the highest point reached"),
    ("cacophony", "a harsh mixture of loud sounds"),
    ("labyrinth", "a complicated maze of paths"),
    ("ebullient", "cheerful and full of energy"),
    ("nostalgia", "a wistful longing for the past"),
    ("aurora", "natural light display in the sky, seen near the poles"),
    ("verdant", "green with grass or other plants"),
    ("tenacity", "the quality of holding firmly to a goal"),
    ("sanguine", "optimistic, especially in a difficult situation"),
    ("liminal", "occupying a position at a threshold or in between"),
]


# ---- helpers ----------------------------------------------------------------
def fetch(url: str, retries: int = 3, timeout: int = 20) -> bytes | None:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
    for attempt in range(1, retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            print(f"warn: {url} failed ({exc}), attempt {attempt}/{retries}", file=sys.stderr)
            if attempt < retries:
                time.sleep(2 * attempt)
    return None


def clean(text: str) -> str:
    """Strip HTML tags, decode entities, collapse whitespace."""
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", unescape(text)).strip()


def truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(",;:. ") + "…"


def md_escape(text: str) -> str:
    return re.sub(r"([\\`*_\[\]<>|])", r"\\\1", text)


def plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


# ---- 1. year countdown ------------------------------------------------------
THEMES = {
    "light": dict(text="#1f2328", muted="#656d76", track="#ebedf0", bar="#40c463"),
    "dark": dict(text="#e6edf3", muted="#8d96a0", track="#2d333b", bar="#39d353"),
}


def year_progress(today: date) -> tuple[int, int, float]:
    """Returns (next_year, days_until_new_year, fraction_of_year_done)."""
    start = date(today.year, 1, 1)
    next_start = date(today.year + 1, 1, 1)
    total = (next_start - start).days
    done = (today - start).days
    return today.year + 1, (next_start - today).days, done / total


def build_svg(theme: str, today: date) -> str:
    c = THEMES[theme]
    target, left, progress = year_progress(today)
    pct = int(progress * 100)  # floor, so it never shows 100% before the new year
    width, height = 854, 84    # same width as the contribution graph / snake

    if today.month == 1 and today.day == 1:
        headline = f"Happy New Year {today.year}!"
    elif left == 1:
        headline = f"Tomorrow is {target}!"
    else:
        headline = f"{plural(left, 'day', 'days')} until {target}"

    bar_w = f"{width * progress:.2f}"
    label = f"{headline.rstrip('!')} - {today.year} is {pct}% done"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{label}">
  <title>{label}</title>
  <style>text {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; }}</style>
  <text x="0" y="16" font-size="12" font-weight="600" letter-spacing="1" fill="{c['muted']}">YEAR COUNTDOWN</text>
  <text x="{width}" y="16" font-size="12" text-anchor="end" fill="{c['muted']}">{today.year} &#183; {pct}% done</text>
  <rect x="0" y="26" width="{width}" height="14" rx="7" fill="{c['track']}"/>
  <rect x="0" y="26" width="{bar_w}" height="14" rx="7" fill="{c['bar']}"/>
  <text x="0" y="72" font-size="20" font-weight="600" fill="{c['text']}">{headline}</text>
</svg>
"""


def render_year_block(today: date) -> str:
    stamp = f"{today:%Y%m%d}"  # cache-buster for GitHub's image proxy
    return (
        f"![Year countdown](./dist/year-countdown.svg?d={stamp}#gh-light-mode-only)\n"
        f"![Year countdown](./dist/year-countdown-dark.svg?d={stamp}#gh-dark-mode-only)"
    )


# ---- 2. holiday of the day --------------------------------------------------
def get_holidays(today: date) -> list[tuple[str, str | None]] | None:
    url = (
        f"https://{HOLIDAY_LANG}.wikipedia.org/api/rest_v1/feed/onthisday/"
        f"holidays/{today:%m}/{today:%d}"
    )
    raw = fetch(url)
    if raw is None:
        return None
    try:
        data = json.loads(raw)
    except ValueError:
        return None

    items: list[tuple[str, str | None]] = []
    for entry in data.get("holidays", []):
        text = clean(entry.get("text", ""))
        if not text:
            continue
        link = None
        for page in entry.get("pages", []):
            link = ((page.get("content_urls") or {}).get("desktop") or {}).get("page")
            if link:
                break
        items.append((text, link))
    return items


def render_holiday_block(today: date, holidays: list[tuple[str, str | None]]) -> str:
    lines = ["### 🎉 It’s a holiday today" if holidays else "### 🎉 Today"]
    if not holidays:
        lines.append("- No notable holidays found for today.")
    for text, link in holidays[:MAX_HOLIDAYS]:
        text = md_escape(truncate(text, 150))
        lines.append(f"- [{text}]({link})" if link else f"- {text}")
    return "\n".join(lines)


# ---- 3. word of the day -----------------------------------------------------
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]

POS = (
    "phrasal verb|noun|verb|adjective|adverb|preposition|conjunction|interjection|"
    "pronoun|numeral|determiner|initialism|acronym|abbreviation|proverb|phrase|"
    "particle|article|contraction|prefix|suffix|symbol|name|idiom|"
    "n|v|adj|adv|prep|conj|interj|pron|num|det|abbrev"
)
WOTD_RE = re.compile(rf"^(?P<word>.+?)\s+(?P<pos>{POS})(?:\s+(?P<rest>.*))?$", re.S)


def extract_wotd(html: str) -> tuple[str, str] | None:
    """Pulls (word, definition) out of a rendered Wiktionary WOTD page.

    The rendered text looks like:
        "Word of the day for December 20  gnisrap n  (programming) The cognitive process ..."
    """
    html = re.sub(r"(?is)<!--.*?-->", " ", html)
    html = re.sub(r"(?is)<(style|script)\b.*?</\1>", " ", html)  # drop embedded CSS/JS
    text = clean(html)

    header = re.search(r"Word of the day for [A-Z][a-z]+ \d{1,2}", text)
    if header:
        text = text[header.end():]
    text = re.sub(r"^[\s·•:–—-]+", "", text)

    m = WOTD_RE.match(text)
    if not m:
        return None
    word = m.group("word").strip()
    definition = (m.group("rest") or "").strip()

    # sanity checks: never publish garbage (CSS leftovers, page chrome, ...)
    if not re.fullmatch(r"\w[\w'’.\- ]{0,39}", word):
        return None
    if re.search(r"[{};]|mw-parser|wotd-", definition):
        return None
    return word, truncate(definition, 200)


def get_wotd(today: date) -> tuple[str, str, str | None] | None:
    """Reads today's page: Wiktionary:Word_of_the_day/<year>/<Month>_<day>."""
    page = f"Wiktionary:Word_of_the_day/{today.year}/{MONTHS[today.month - 1]}_{today.day}"
    url = (
        "https://en.wiktionary.org/w/api.php?action=parse&prop=text&format=json"
        "&formatversion=2&disableeditsection=1&disablelimitreport=1&redirects=1"
        f"&page={urllib.parse.quote(page)}"
    )
    raw = fetch(url)
    if raw is None:
        return None
    try:
        html = json.loads(raw)["parse"]["text"]
    except (ValueError, KeyError, TypeError):
        print(f"warn: no word-of-the-day page for {page}", file=sys.stderr)
        return None

    parsed = extract_wotd(html)
    if parsed is None:
        print("warn: could not parse the word-of-the-day page", file=sys.stderr)
        return None
    word, definition = parsed
    return word, definition, f"https://en.wiktionary.org/wiki/{urllib.parse.quote(word)}"


def fallback_wotd(today: date) -> tuple[str, str, str | None]:
    word, definition = FALLBACK_WORDS[today.timetuple().tm_yday % len(FALLBACK_WORDS)]
    return word, definition, f"https://en.wiktionary.org/wiki/{word}"


def render_word_block(wotd: tuple[str, str, str | None]) -> str:
    word, definition, link = wotd
    title = f"[{md_escape(word)}]({link})" if link else md_escape(word)
    text = f"**{title}**" + (f" — {md_escape(definition)}" if definition else "")
    return f"### 📖 Word of the day\n{text}"


# ---- README plumbing --------------------------------------------------------
BLOCKS = ("YEAR", "HOLIDAY", "WORD")


def ensure_markers(text: str) -> str:
    """Adds any missing <!-- NAME:START/END --> markers, so it works even with an old README.

    New blocks go right after the last existing block, or, if there is none,
    after the first heading (so they appear above the snake).
    """
    missing = [n for n in BLOCKS if f"<!-- {n}:START -->" not in text]
    if not missing:
        return text
    skeleton = "\n\n".join(f"<!-- {n}:START -->\n<!-- {n}:END -->" for n in missing)

    ends = [m.end() for n in BLOCKS for m in re.finditer(rf"<!-- {n}:END -->", text)]
    if ends:
        pos = max(ends)
    else:
        heading = re.search(r"^#.*$", text, re.M)
        pos = heading.end() if heading else 0
    prefix, suffix = text[:pos], text[pos:]
    if not prefix:
        return f"{skeleton}\n\n{suffix.lstrip()}"
    return f"{prefix.rstrip()}\n\n{skeleton}\n\n{suffix.lstrip()}"


def replace_block(text: str, name: str, content: str) -> str:
    pattern = re.compile(rf"(<!-- {name}:START -->)(.*?)(<!-- {name}:END -->)", re.S)
    if not pattern.search(text):
        raise SystemExit(f"README.md is missing the <!-- {name}:START/END --> markers")
    return pattern.sub(lambda m: f"{m.group(1)}\n{content}\n{m.group(3)}", text)


def main() -> None:
    override = os.environ.get("TODAY")  # for testing: TODAY=2026-12-31
    today = (
        date.fromisoformat(override)
        if override
        else datetime.now(ZoneInfo(TIMEZONE)).date()
    )

    DIST.mkdir(exist_ok=True)
    (DIST / "year-countdown.svg").write_text(build_svg("light", today), encoding="utf-8")
    (DIST / "year-countdown-dark.svg").write_text(build_svg("dark", today), encoding="utf-8")

    text = ensure_markers(README.read_text(encoding="utf-8"))
    text = replace_block(text, "YEAR", render_year_block(today))

    holidays = get_holidays(today)
    if holidays is not None:
        text = replace_block(text, "HOLIDAY", render_holiday_block(today, holidays))
    else:
        print("warn: holidays unavailable, keeping the previous block", file=sys.stderr)

    wotd = get_wotd(today)
    if wotd is None:
        print("warn: Wiktionary word of the day unavailable, using the built-in word list", file=sys.stderr)
        wotd = fallback_wotd(today)
    text = replace_block(text, "WORD", render_word_block(wotd))

    README.write_text(text, encoding="utf-8")
    print(f"README updated for {today.isoformat()}")


if __name__ == "__main__":
    main()
