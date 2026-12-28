"""What the television gets: channels, programmes and films by name."""
import pytest
from conftest import NOON, ask
from ovos_media_provider_tv.provider import fits

from ovos_tv_provider_archive import catalogue


def test_the_channels(tv):
    channels = {c.id: c for c in tv.channels("da-DK", "DK")}
    assert {"cartoons", "space", "christmas"} <= set(channels) and "own" not in channels
    assert not any(fits(c) for c in channels.values()) and channels["cartoons"].name != "Cartoons"


def test_a_programme_without_holes(tv):
    for channel in tv.channels("en-US", "US"):
        rows = tv.programmes(channel.id, NOON, NOON + 6 * 3600, "en-US")
        assert rows[0].start <= NOON < rows[0].end and rows[-1].end >= NOON + 6 * 3600
        assert all(a.end == b.start for a, b in zip(rows, rows[1:]))
        assert all(r.url.startswith("https://archive.org/download/") and r.licence and r.title for r in rows)


def titles(tv, said, lang="en-US", country="US"):
    tv.channels(lang, country)
    return [f.title for f in tv.find(said, lang)]


def test_films_by_name(tv):
    assert titles(tv, "a is for atom") == ["A Is for Atom"] == titles(tv, "A is for atoms")
    assert titles(tv, "neptune nonsense") == ["Felix the Cat: Neptune Nonsense"]
    assert titles(tv, "sherlock jr")                       # muted films too: the television shows them itself
    tv.settings["older"] = True
    for f in catalogue.FILMS.values():
        assert f["title"] in titles(tv, f["title"]), f["title"]


@pytest.mark.parametrize("said", ["", "film", "noget musik", "kim larsen", "jazz", "dr p1", "nyhederne", "radio", "christmas songs"])
def test_nothing_else(tv, said):
    assert titles(tv, said) == []


def test_not_free_in_germany(tv):
    assert titles(tv, "Design for Dreaming", "da-DK", "DK") and not titles(tv, "Design for Dreaming", "de-DE", "DE")


def test_the_control_panel(tv):
    assert ask(tv, "settings") == {"languages": "all", "older": False}
    before = len(tv.find("", "en-US"))
    ask(tv, "save", languages="none", older=True)
    assert tv.settings["older"] is True and tv.calls == {"save": 1, "changed": 1} and before == 0
    ask(tv, "save", languages="nonsense")
    assert ask(tv, "settings") == {"languages": "all", "older": False}


def test_after_shutdown_it_hears_nothing(tv):
    tv.shutdown()
    with pytest.raises(IndexError):
        ask(tv, "settings")
