"""The user's own films: links, the archive's answers, and the channel."""
import pytest
from conftest import NOON, ask
from ovos_bus_client.message import Message

from ovos_tv_provider_archive import own

SERIES = {"metadata": {"title": "A series", "creator": ["Somebody"], "year": "1920"}, "files": [
    {"name": "ep1.mp4", "source": "original", "format": "MPEG4", "length": "600", "height": "1080"},
    {"name": "ep1.ia.mp4", "source": "derivative", "original": "ep1.mp4", "format": "h.264 IA", "length": "10:00", "height": "480"},
    {"name": "ep2_512kb.mp4", "format": "512Kb MPEG4", "length": "300.5", "height": "240"},
    {"name": "ep2.ogv", "format": "Ogg Video", "length": "300"},
    {"name": "cover.jpg", "format": "JPEG"}]}
LINK = "https://archive.org/details/a-series"


@pytest.mark.parametrize("link, item", [
    (LINK, "a-series"), (" https://www.archive.org/details/a-series/ep1.mp4?x=1 ", "a-series"),
    ("https://archive.org/download/a-series", "a-series"), ("https://example.org/details/a-series", None),
    ("https://archive.org.example.org/details/a", None), ("https://archive.org/details/../x", None), ("", None), (None, None)])
def test_links(link, item):
    assert own.item_of(link) == item


def test_a_series_is_one_film_per_episode():
    found = own.read("a-series", SERIES)
    assert [(f["file"], f["seconds"], f["title"]) for f in found["films"]] == [("ep1.ia.mp4", 600, "ep1"), ("ep2_512kb.mp4", 300, "ep2")]
    assert found["by"] == "Somebody" and found["year"] == "1920"


@pytest.mark.parametrize("answer", [{}, {"is_dark": True, "files": SERIES["files"]},
                                    {"metadata": {"access-restricted-item": "true"}, "files": SERIES["files"]}])
def test_nothing_to_play(answer):
    assert own.read("x", answer)["films"] == []


@pytest.fixture(autouse=True)
def archive(tv):
    tv.asked = []

    def answer(item):
        tv.asked.append(item)
        return SERIES
    tv._ask_archive = answer


def test_added_and_watched_and_removed(tv):
    tv.channels("en-US", "US")
    assert ask(tv, "own.add", link=LINK, sure=True) == {"added": 2}
    ask(tv, "own.add", link=LINK, sure=True)              # once more: still once
    assert ask(tv, "own.list")["items"] == [{"id": "a-series", "title": "A series", "count": 2, "minutes": 15}]
    assert tv.channels("en-US", "US")[-1].name == "My films" and tv.calls["changed"] == 2
    film = tv.programmes("own", NOON, NOON + 900, "en-US")[0]
    assert film.url.startswith("https://archive.org/download/a-series/ep") and film.licence == "Added by you"
    assert tv.find("ep1", "en-US")[0].title == "ep1"
    assert ask(tv, "own.remove", id="a-series") == {"removed": True}
    assert "own" not in [c.id for c in tv.channels("en-US", "US")]


def test_the_user_must_say_they_have_checked_the_licence(tv):
    assert ask(tv, "own.add", link=LINK, sure=False) == {"error": "tv_archive.own_must"}
    assert tv.asked == [] and tv._own() == []


def test_what_goes_wrong_is_said(tv):
    assert ask(tv, "own.add", link="https://example.org/x", sure=True) == {"error": "tv_archive.own_bad"}


def test_no_videos_or_no_answer(tv):
    tv._ask_archive = lambda item: {}
    assert tv._add_own({"link": LINK, "sure": True}) == {"error": "tv_archive.own_none"}

    def offline(item):
        raise OSError("offline")
    tv._ask_archive = offline
    assert tv._add_own({"link": LINK, "sure": True}) == {"error": "tv_archive.own_failed"}


def test_local_only_asks_nobody(tv):
    tv.bus.emit(Message("ovos.local_only.changed", {"enabled": True}))
    assert tv._add_own({"link": LINK, "sure": True}) == {"error": "tv_archive.own_failed"} and tv.asked == []
