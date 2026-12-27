"""Every film says why it is free, and every language has every text."""
import re
import runpy

import pytest
from conftest import LANGS, ROOT, load

from ovos_skill_archive_tv import catalogue

INTENTS = ("watch", "start", "next", "previous", "whatson", "list", "subtitles_on", "subtitles_off",
           "my_language", "all_languages")
EN = ROOT / "locale" / "en-US"


@pytest.mark.parametrize("film", catalogue.FILMS)
def test_a_film_says_why_it_is_free(film):
    f = catalogue.FILMS[film]
    assert f["basis"] in ("cc", "gov", "life", "us") and len(f["why"]) > 10
    assert f["title"] and f["file"].endswith(".mp4") and f["seconds"] > 0
    assert f["lang"] in ("", "en", "da") and f.get("age", 0) in (0, 12)
    if f["basis"] == "cc":
        assert f["why"].startswith("CC BY") and f["by"]


def test_every_film_is_on_a_channel():
    on = [film for c in catalogue.CHANNELS.values() for film in c["films"]]
    assert set(on) == set(catalogue.FILMS) and len(on) == len(set(on))


def test_the_list_of_films_is_up_to_date():
    page = runpy.run_path(str(ROOT / "tools" / "films_md.py"))["page"]
    assert (ROOT / "docs" / "films.md").read_text(encoding="utf-8") == page(), "run tools/films_md.py"


def _fields(text):
    return set(re.findall(r"\{\w+\}", text))


@pytest.mark.parametrize("lang", LANGS)
def test_texts(lang):
    english, texts = load(EN / "tv.json"), load(ROOT / "locale" / lang / "tv.json")
    assert list(texts["channels"]) == list(catalogue.CHANNELS) + ["own"]
    for part in ("say", "screen"):
        assert set(texts[part]) == set(english[part])
        for key, text in english[part].items():
            assert texts[part][key] and _fields(texts[part][key]) == _fields(text), (lang, key)


@pytest.mark.parametrize("lang", LANGS)
def test_a_name_means_one_channel_and_can_be_said(lang):
    channels = load(ROOT / "locale" / lang / "tv.json")["channels"]
    names = [n for c in channels.values() for n in c["names"]]
    assert len(names) == len(set(names)) and all(n == n.lower() for n in names)
    for line in (ROOT / "locale" / lang / "watch.intent").read_text(encoding="utf-8").splitlines():
        assert "(" + "|".join(names) + ")" in line, lang


@pytest.mark.parametrize("lang", LANGS)
def test_intents(lang):
    seen = set()
    for name in INTENTS:
        lines = (ROOT / "locale" / lang / f"{name}.intent").read_text(encoding="utf-8").splitlines()
        assert len(lines) >= 3, (lang, name)
        for line in lines:
            assert line.count("(") == line.count(")") and line.count("[") == line.count("]") and "{" not in line
            assert line not in seen
            seen.add(line)


@pytest.mark.parametrize("lang", LANGS)
def test_skill_json(lang):
    info = load(ROOT / "locale" / lang / "skill.json")
    assert info["skill_id"] == "ovos-skill-archive-tv.emkay-voice" and info["author"] == "emkay-voice"
    assert info["license"] == "Apache-2.0" and "emkay" in info["tags"]
    assert info["icon"].endswith("/main/icon.png") and len(info["examples"]) >= 5


@pytest.mark.parametrize("lang", LANGS)
def test_control_panel_texts(lang):
    page = (ROOT / "controlpanel.json").read_text(encoding="utf-8")
    wanted = set(re.findall(r'"(archive_tv\.[\w]+)"', page))
    # and those an answer to the page names
    wanted |= {f"archive_tv.own_{e}" for e in ("bad", "must", "none", "failed")}
    assert wanted == set(load(ROOT / "locale" / lang / "controlpanel.json"))


def test_the_control_panel_takes_the_page():
    # the panel's rule for a page's id (docs/controlpanel.schema.json); a page that breaks it is not shown
    assert re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", load(ROOT / "controlpanel.json")["id"])
