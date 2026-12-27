#!/usr/bin/env python3
"""Write docs/films.md, the readable list of every film and why it is free,
from films.json:  python tools/films_md.py"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def page():
    data = json.loads((ROOT / "films.json").read_text(encoding="utf-8"))
    names = json.loads((ROOT / "locale/en-US/tv.json").read_text(encoding="utf-8"))["channels"]
    out = ["# The films, and why each is free to show", "",
           "Written by `tools/films_md.py` from [films.json](../films.json) – change that one.",
           "The grounds are explained in the [README](../README.md#why-the-films-are-free).", ""]
    for channel in data["channels"]:
        out += [f"## {names[channel['id']]['name']}", "", "| Film | Year | By | Minutes | Ground | Why |", "|---|---|---|---|---|---|"]
        for film in channel["films"]:
            f = data["films"][film]
            age = " (from about 12)" if f.get("age") else ""
            out.append(f"| [{f['title']}](https://archive.org/details/{film}){age} | {f['year'] or ''} | {f['by']} "
                       f"| {round(f['seconds'] / 60) or 1} | `{f['basis']}` | {f['why']} |")
        out.append("")
    return "\n".join(out)


if __name__ == "__main__":
    (ROOT / "docs/films.md").write_text(page(), encoding="utf-8")
