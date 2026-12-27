"""Shared fixtures. The package is installed (pip install -e .), so it is
imported as ovos_tv_provider_archive."""
import datetime
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

# keep the tests' configuration and data out of the user's folders
_TMP = tempfile.mkdtemp(prefix="tv-archive-tests-")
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


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


@pytest.fixture
def tv():
    """The provider as the television starts it: saved and changed count how often they are called."""
    from ovos_utils.fakebus import FakeBus
    from ovos_tv_provider_archive import ArchiveProvider
    calls = {"save": 0, "changed": 0}

    def count(name):
        calls[name] += 1
    p = ArchiveProvider(bus=FakeBus(), settings={}, save=lambda: count("save"), changed=lambda: count("changed"))
    p.calls = calls
    p._today = lambda: datetime.date(2026, 12, 27)
    yield p
    p.shutdown()


def ask(tv, name, /, **data):
    from ovos_bus_client.message import Message
    answers = []
    tv.bus.on(f"ovos.tv.archive.{name}.response", lambda m: answers.append(m.data))
    tv.bus.emit(Message(f"ovos.tv.archive.{name}", data))
    return answers[0]
