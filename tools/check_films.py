#!/usr/bin/env python3
"""Ask the Internet Archive whether every film is still there, with the file
and the length films.json says. Exits 1 with a list of those that are not.

    python tools/check_films.py
"""
import json
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

FILMS = json.loads((Path(__file__).resolve().parents[1] / "films.json").read_text(encoding="utf-8"))["films"]


def seconds(length):
    total = 0.0
    for part in str(length or 0).split(":"):
        total = total * 60 + float(part)
    return total


def check(film):
    f, answer = FILMS[film], None
    for _ in range(3):
        try:
            with urllib.request.urlopen(f"https://archive.org/metadata/{film}", timeout=60) as r:
                answer = json.load(r)
            break
        except OSError as e:
            problem = f"no answer ({e})"
    if answer is None:
        return f"{film}: {problem}"
    if answer.get("is_dark") or not answer.get("files"):
        return f"{film}: taken down"
    files = {x["name"]: x for x in answer["files"]}
    if f["file"] not in files:
        return f"{film}: no file {f['file']}"
    if abs(seconds(files[f["file"]].get("length")) - f["seconds"]) > 5:
        return f"{film}: {files[f['file']].get('length')} s long, not {f['seconds']}"
    if "subtitles" in f and f["subtitles"] not in files:
        return f"{film}: no subtitles {f['subtitles']}"
    return None


if __name__ == "__main__":
    with ThreadPoolExecutor(6) as pool:
        wrong = [w for w in pool.map(check, FILMS) if w]
    print("\n".join(wrong) or f"all {len(FILMS)} films are there")
    sys.exit(bool(wrong))
