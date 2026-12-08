#!/usr/bin/env python3
"""Update citation counts for the research page from Google Scholar.

Reads the Google Scholar profile, matches each paper listed in PAPERS by
title, and writes two files:

  files/citations.json          what the website reads
  files/citations_history.json  dated snapshots, used for the 6-month change
                                and, when Scholar gives no per-year figures,
                                for the "this year" count (needs a snapshot
                                dated close to 1 January)

Run from the repository root:  python scripts/update_citations.py
If Google Scholar refuses the request, the script exits with an error and
leaves both files untouched, so the site keeps showing the last good numbers.
"""
import datetime as dt
import json
import sys
from pathlib import Path

SCHOLAR_ID = "I0oFwVgAAAAJ"

# key used in research.html (data-paper="...")  ->  start of the title on Scholar
PAPERS = {
    "reho": "Does personality affect the allocation of resources within households",
    "jebo": "Artificial intelligence and firm-level productivity",
    "rp": "Artificial intelligence and industrial innovation",
}

RECENT_DAYS = 180       # window for the "recent" change
TOLERANCE_DAYS = 30     # a snapshot must be this close to the date being compared
KEEP_DAYS = 400         # drop snapshots older than this

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "files" / "citations.json"
HISTORY = ROOT / "files" / "citations_history.json"


def norm(title):
    return "".join(c for c in title.lower() if c.isalnum())


def fetch_from_scholar():
    """Return {key: {"cites": int, "this_year": int or None}}."""
    from scholarly import scholarly

    author = scholarly.search_author_id(SCHOLAR_ID)
    author = scholarly.fill(author, sections=["publications"])
    year = str(dt.date.today().year)
    result = {}
    for key, title in PAPERS.items():
        # several Scholar entries can match (versions); keep the most cited
        matches = [p for p in author["publications"]
                   if norm(p["bib"].get("title", "")).startswith(norm(title))]
        if not matches:
            print(f"warning: no Scholar entry found for '{key}'", file=sys.stderr)
            continue
        pub = max(matches, key=lambda p: p.get("num_citations", 0))
        this_year = None
        try:  # the per-year breakdown needs one extra request per paper
            filled = scholarly.fill(pub)
            per_year = filled.get("cites_per_year", {})
            this_year = int(per_year.get(int(year), per_year.get(year, 0)))
        except Exception as err:
            print(f"warning: no per-year data for '{key}': {err}", file=sys.stderr)
        result[key] = {"cites": int(pub.get("num_citations", 0)), "this_year": this_year}
    return result


def gained_since(history, key, cites_now, target):
    """Citations gained since the snapshot closest to the date `target`.

    Returns None when no snapshot lies within TOLERANCE_DAYS of that date.
    """
    dated = [(dt.date.fromisoformat(d), snap[key]) for d, snap in history.items()
             if key in snap]
    near = [(abs((d - target).days), n) for d, n in dated
            if abs((d - target).days) <= TOLERANCE_DAYS]
    if not near:
        return None
    return max(0, cites_now - min(near)[1])


def main():
    today = dt.date.today()
    try:
        current = fetch_from_scholar()
    except Exception as err:
        sys.exit(f"Google Scholar request failed, nothing changed: {err}")
    if not current:
        sys.exit("No papers matched on Google Scholar, nothing changed.")

    history = json.loads(HISTORY.read_text()) if HISTORY.exists() else {}
    history[today.isoformat()] = {k: v["cites"] for k, v in current.items()}
    cutoff = today - dt.timedelta(days=KEEP_DAYS)
    history = {d: s for d, s in history.items() if dt.date.fromisoformat(d) >= cutoff}

    papers = {}
    for key, values in current.items():
        this_year = values["this_year"]
        if this_year is None:  # Scholar gave no per-year data: use the 1 January snapshot
            this_year = gained_since(history, key, values["cites"], dt.date(today.year, 1, 1))
        papers[key] = {
            "cites": values["cites"],
            "this_year": this_year,
            "recent": gained_since(history, key, values["cites"],
                                   today - dt.timedelta(days=RECENT_DAYS)),
        }

    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps({"updated": today.isoformat(), "papers": papers}, indent=2) + "\n")
    HISTORY.write_text(json.dumps(history, indent=2, sort_keys=True) + "\n")
    print(json.dumps(papers, indent=2))


if __name__ == "__main__":
    main()
