"""The channels and their films (films.json), and which of them may be shown.

Only films in films.json are ever shown. Each says why it is free (`why`) and
on what ground (`basis`):

  cc    its makers gave it a Creative Commons licence
  gov   made by the United States government (NASA too)
  life  the people behind it died more than 70 years ago
  us    an American film whose copyright has run out in the United States. The
        EU then counts it as free as well (the shorter term, directive
        2006/116/EC article 7) - except Germany, which has a treaty of its own
        with the United States from 1892, so there these films are left out.
"""
import json
from pathlib import Path

DATA = json.loads((Path(__file__).parent / "films.json").read_text(encoding="utf-8"))
FILMS = DATA["films"]
CHANNELS = {c["id"]: c for c in DATA["channels"]}
#: grounds that don't hold in a country
NOT_IN = {"us": {"DE"}}
#: which films, by language: every film, or only those one can follow
LANGUAGES = ("all", "mine", "none")


def in_season(channel, today):
    """Christmas is only on around Christmas."""
    season = CHANNELS[channel].get("season")
    if not season:
        return True
    first, last = season
    day = today.strftime("%m-%d")
    return first <= day <= last if first <= last else day >= first or day <= last


def films(channel, lang="en-US", country="", languages="all", older=False):
    """The ids of the films a channel shows here. `languages`: "all", "mine"
    (in the user's language, or with nothing to understand) or "none" (nothing
    to understand); `older`: also films for about 12 years and up."""
    mine = lang.split("-")[0].lower()
    out = []
    for film in CHANNELS[channel]["films"]:
        f = FILMS[film]
        if country.upper() in NOT_IN.get(f["basis"], ()):
            continue
        if f.get("age", 0) and not older:
            continue
        if languages == "none" and f["lang"] or languages == "mine" and f["lang"] not in ("", mine):
            continue
        out.append(film)
    return out


def lineup(today, **choices):
    """{channel: [film ids]}: the channels with something to show, in order."""
    out = {}
    for channel in CHANNELS:
        if in_season(channel, today):
            shown = films(channel, **choices)
            if shown:
                out[channel] = shown
    return out
