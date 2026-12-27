"""The user's own films: links, the archive's answers, and the channel."""
import pytest
from test_skill import ask, params, say

from ovos_skill_archive_tv import own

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


@pytest.fixture
def tv(skill):
    skill.asked = []

    def archive(item):
        skill.asked.append(item)
        return SERIES
    skill._ask_archive = archive
    return skill


def test_added_and_watched_and_removed(tv):
    assert ask(tv, "own.add", link=LINK, sure=True) == {"added": 2}
    ask(tv, "own.add", link=LINK, sure=True)              # once more: still once
    assert ask(tv, "own.list")["items"] == [{"id": "a-series", "title": "A series", "count": 2, "minutes": 15}]
    tv.handle_watch(say("show my own channel"))
    p = params(tv.pages[0])
    channel = p["channels"][-1]
    assert p["channel"] == "own" == channel["id"] and channel["name"] == "My films"
    film = p["films"][channel["plan"][0][1]]
    assert film["url"].startswith("https://archive.org/download/a-series/ep") and film["licence"] == "Added by you"
    assert ask(tv, "own.remove", id="a-series") == {"removed": True}
    assert "own" not in tv._lineup()


def test_the_user_must_say_they_have_checked_the_licence(tv):
    assert ask(tv, "own.add", link=LINK, sure=False) == {"error": "archive_tv.own_must"}
    assert tv.asked == [] and tv._own() == []


def test_what_goes_wrong_is_said(tv):
    assert ask(tv, "own.add", link="https://example.org/x", sure=True) == {"error": "archive_tv.own_bad"}


def test_no_videos_or_no_answer(tv):
    tv._ask_archive = lambda item: {}
    assert tv._add_own({"link": LINK, "sure": True}) == {"error": "archive_tv.own_none"}

    def offline(item):
        raise OSError("offline")
    tv._ask_archive = offline
    assert tv._add_own({"link": LINK, "sure": True}) == {"error": "archive_tv.own_failed"}


def test_local_only_asks_nobody(tv):
    tv._local_only = True
    assert tv._add_own({"link": LINK, "sure": True}) == {"error": "archive_tv.own_failed"} and tv.asked == []


def test_without_own_films_there_is_no_own_channel(tv):
    tv.handle_watch(say("show my own channel"))
    assert tv.pages == [] and "My films" in tv.said[0]
