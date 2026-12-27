"""Shared fixtures. The package is installed (pip install -e .), so it is
imported as ovos_skill_archive_tv."""
import itertools
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

# keep the tests' configuration and data out of the user's folders
_TMP = tempfile.mkdtemp(prefix="archive-tv-tests-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(_TMP, "config")
os.environ["XDG_DATA_HOME"] = os.path.join(_TMP, "data")

import pytest  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
#: Emkay's languages (emkay-voice/design's languages.json) have every text. Other
#: languages come one file at a time from OVOS Localize, so they may be partial.
LANGS = ["ca-ES", "da-DK", "de-DE", "en-US", "es-ES", "eu-ES", "fr-FR", "gl-ES", "it-IT", "nb-NO", "nl-NL",
         "pt-BR", "pt-PT", "sv-SE"]
#: 27 December 2026, 12:00 UTC
NOON = 1798372800
_ids = itertools.count(1)


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


class Timer:
    def __init__(self, seconds, fn):
        self.seconds, self.fn, self.cancelled = seconds, fn, False

    def cancel(self):
        self.cancelled = True


@pytest.fixture
def skill():
    from ovos_utils.fakebus import FakeBus
    from ovos_skill_archive_tv import ArchiveTVSkill
    ArchiveTVSkill.__del__ = lambda self: None
    s = ArchiveTVSkill(bus=FakeBus(), skill_id=f"ovos-skill-archive-tv.test{next(_ids)}")
    s.said, s.pages, s.released, s.timers = [], [], 0, []
    s.speak = lambda text, *a, **k: s.said.append(text)
    s.gui.show_html = lambda html, **k: s.pages.append(html)

    def release():
        s.released += 1

    def later(seconds, fn):
        s.timers.append(Timer(seconds, fn))
        return s.timers[-1]
    s.gui.release = release
    s._later = later
    s._now = lambda: NOON
    yield s
    s.shutdown()
