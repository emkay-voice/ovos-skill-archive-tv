"""A film by its name, for OVOS' media player. Needs mediavocab and OPM's provider template (OCP brings both)."""
import json

import pytest

pytest.importorskip("mediavocab")
pytest.importorskip("ovos_plugin_manager.templates.media_provider")
from mediavocab import MediaType, Signals  # noqa: E402

from ovos_skill_archive_tv import catalogue, provider  # noqa: E402


@pytest.fixture
def tv(monkeypatch):
    p = provider.ArchiveTVProvider()
    p.settings = {}
    monkeypatch.setattr(p, "_settings", lambda: p.settings)
    return p


def ask(tv, title, lang="da-DK", **more):
    medium = more.pop("medium", None)
    return [r.work.title for r in tv.search(Signals(title=title, medium=medium), lang, **more)]


@pytest.mark.parametrize("said,lang", [
    ("a is for atom", "en-US"), ("the film a is for atom", "en-US"), ("filmen a is for atom", "da-DK"),
    ("la película a is for atom", "es-ES"), ("a is for atoms", "da-DK")])
def test_a_named_film(tv, said, lang):
    assert ask(tv, said, lang)[0] == "A Is for Atom"


def test_a_named_film_in_german(tv):
    assert ask(tv, "den Film Big Buck Bunny", "de-DE") == ["Big Buck Bunny"]


def test_half_a_title(tv):
    assert ask(tv, "neptune nonsense")[0] == "Felix the Cat: Neptune Nonsense"
    assert len(ask(tv, "felix the cat")) == 2


def test_every_film_with_sound_is_found_by_its_title(tv):
    tv.settings = {"older": True}
    for f in catalogue.FILMS.values():
        if not f.get("mute"):
            assert f["title"] in ask(tv, f["title"]), f["title"]


@pytest.mark.parametrize("said", ["", None, "film", "en film", "noget musik", "kim larsen", "jazz", "dr p1", "nyhederne", "yatzy",
                                  "spring time by some band", "yesterday", "radio", "christmas songs"])
def test_nothing_else(tv, said):
    assert ask(tv, said) == []


def test_music_is_not_a_film(tv):
    assert ask(tv, "spring", medium=MediaType.MUSIC) == []
    assert ask(tv, "spring", medium=MediaType.MOVIE) == ["Spring"]


def test_a_device_without_a_screen(tv):
    assert ask(tv, "sintel", supported_playback_types={"audio"}) == []


def test_muted_films_stay_on_the_channels(tv):
    assert ask(tv, "Sherlock Jr.") == [] and ask(tv, "The General") == []


def test_not_free_in_germany(tv):
    assert ask(tv, "Design for Dreaming", region="DK") and not ask(tv, "Design for Dreaming", region="DE")
    assert not ask(tv, "Design for Dreaming", "de-DE")


def test_older_films_only_when_wanted(tv):
    title = next(f["title"] for f in catalogue.FILMS.values() if f.get("age") and not f.get("mute"))
    assert title not in ask(tv, title)
    tv.settings = {"older": True}
    assert title in ask(tv, title)


def test_the_users_own_films(tv):
    tv.settings = {"own": [{"item": "DuckandC1951", "by": "", "year": 1951,
                            "films": [{"title": "Duck and Cover", "file": "Duck and C.mp4", "seconds": 555}]}]}
    found = tv.search(Signals(title="duck and cover"), "da-DK")
    assert found[0].uri == "https://archive.org/download/DuckandC1951/Duck%20and%20C.mp4"
    assert found[0].match_confidence >= 0.95


def test_reads_the_skills_settings(tmp_path, monkeypatch):
    monkeypatch.setattr("ovos_config.locations.get_xdg_config_save_path", lambda *a: str(tmp_path))
    p = provider.ArchiveTVProvider()
    assert p._settings() == {}
    folder = tmp_path / "skills" / provider.SKILL
    folder.mkdir(parents=True)
    (folder / "settings.json").write_text(json.dumps({"older": True}))
    assert p._settings() == {"older": True}
