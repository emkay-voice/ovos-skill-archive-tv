"""A film by its name: "play Duck and Cover".

The channels are television: what is on is on. This MediaProvider
(opm.media.provider "archive-tv") hands the same hand-picked films to OVOS'
media player (OCP), so one you remember can be seen again, from the start and
with pause. The films the user added in the control panel are here too.

It answers only when a film is named, and only with films this skill may show
here (catalogue.py). Films the channels show without sound, because the music
put on them later isn't free, are left out: the media player can't mute one.

Only OCP loads this file, and it brings mediavocab and the provider template.
"""
import json
import re
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path
from urllib.parse import quote

from mediavocab import MediaType, Release, Work
from ovos_plugin_manager.templates.media_provider import MediaProvider

from . import catalogue

NAME = "archive-tv"
SKILL = "ovos-skill-archive-tv.emkay-voice"
LOCALE = Path(__file__).parent / "locale"
PAGE_IMAGE = "https://archive.org/services/img/{item}"
DOWNLOAD = "https://archive.org/download/{item}/{file}"
#: what a film can be asked for as; None is "play {something}"
FILMS = {None, MediaType.GENERIC, MediaType.MOVIE, MediaType.SHORT_FILM, MediaType.EPISODIC_SERIES, MediaType.TV}
#: a name this like the title is taken for it ("duck and covers")
ALIKE = 0.8


def words(text):
    """The words of a title or a sentence, without accents and signs."""
    text = unicodedata.normalize("NFKD", (text or "").lower().replace("&", " and "))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^\w\s]", " ", text.replace("'", "").replace("’", "")).split()


def film_words(lang):
    """"the film", "tegnefilmen": what is said beside the title (film.voc)."""
    found = []
    for folder in LOCALE.iterdir():
        if folder.name.split("-")[0] in {(lang or "en").replace("_", "-").split("-")[0].lower(), "en"}:
            file = folder / "film.voc"
            if file.is_file():
                found += [words(line) for line in file.read_text(encoding="utf-8").splitlines() if line.strip()]
    return sorted(found, key=len, reverse=True)


def without(said, extra):
    """`said` without the words for a film at its beginning and end."""
    again = True
    while again:
        again = False
        for w in extra:
            if len(w) < len(said) and said[:len(w)] == w:
                said, again = said[len(w):], True
            if len(w) < len(said) and said[-len(w):] == w:
                said, again = said[:-len(w)], True
    return said


def score(said, title):
    """How sure we are that `said` (words) is this film, 0 to 1."""
    names = [words(title)]
    if ":" in title:                              # "Felix the Cat: Neptune Nonsense" is also either half
        names += [words(part) for part in title.split(":")]
    best = 0
    for place, name in enumerate(names):
        bare = [name, name[1:]] if name[:1] in (["the"], ["a"], ["an"]) and len(name) > 1 else [name]
        for n in bare:
            alike = SequenceMatcher(None, " ".join(said), " ".join(n)).ratio()
            if alike >= ALIKE:
                best = max(best, alike - 0.03 * bool(place))
    return best


class ArchiveTVProvider(MediaProvider):
    """The films of Archive TV, by name."""

    name = NAME
    media_types = {MediaType.MOVIE, MediaType.SHORT_FILM, MediaType.EPISODIC_SERIES, MediaType.TV}

    def _settings(self):
        """The skill's own settings, read fresh: the user's films and "older"."""
        try:
            from ovos_config.locations import get_xdg_config_save_path
            file = Path(get_xdg_config_save_path()) / "skills" / SKILL / "settings.json"
            return json.loads(file.read_text(encoding="utf-8"))
        except (ImportError, OSError, ValueError):
            return {}

    def films(self, lang, region):
        """[(film, archive.org item)] that may be shown here, with their own sound."""
        settings, country = self._settings(), (region or lang.split("-")[-1]).upper()
        found = [(f, item) for item, f in catalogue.FILMS.items()
                 if not f.get("mute") and country not in catalogue.NOT_IN.get(f["basis"], ())
                 and (settings.get("older") or not f.get("age"))]
        return found + [(f, own["item"]) for own in settings.get("own") or [] for f in own["films"]]

    def search(self, signals, lang="en-us", *, supported_playback_types=None, blocked_genres=None,
               region=None, session_id=None):
        if signals.medium not in FILMS or supported_playback_types and "video" not in supported_playback_types:
            return []
        said = without(words(signals.title), film_words(lang))
        if not said:
            return []
        found = [(score(said, f["title"]), f, item) for f, item in self.films(lang, region)]
        found = sorted((x for x in found if x[0]), key=lambda x: -x[0])[:5]
        return [Release(work=Work(title=f["title"], media_type=MediaType.SHORT_FILM, runtime=f.get("seconds")),
                        uri=DOWNLOAD.format(item=item, file=quote(f["file"])), image=PAGE_IMAGE.format(item=item),
                        platform=NAME, match_confidence=round(min(sure, 1), 2)) for sure, f, item in found]
