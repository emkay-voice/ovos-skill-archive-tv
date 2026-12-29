# Copyright 2026 emkay-voice
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Old television for ovos-media-provider-tv, from the Internet Archive: cartoons, space, trains, the first films ever made.
Each channel plays its films day and night, and what is on is worked out from the clock, so every device shows the
same without a server. Only films we have chosen and that are free to show, and those the user adds. See README.md.
"""
import datetime
import json
import logging
import re
from difflib import SequenceMatcher
from pathlib import Path
from urllib.parse import quote

from ovos_bus_client.message import Message
from ovos_media_provider_tv.provider import FILMS, Channel, Programme, TVProvider

from . import catalogue, own, schedule

LOG = logging.getLogger(__name__)
BUS = "ovos.tv.archive."
#: the channel with the user's own films
OWN = "own"
LICENCES = {"cc": "Creative Commons", "gov": "Public domain", "life": "Public domain", "us": "Public domain"}
DOWNLOAD = "https://archive.org/download/{film}/{file}"
#: the same files, but a page may read them (subtitles)
READABLE = "https://archive.org/cors/{film}/{file}"
#: a name this like the title is taken for it
ALIKE = 0.85


def words(text):
    return " ".join(re.findall(r"\w+", (text or "").lower().replace("'", "").replace("’", "")))


class ArchiveProvider(TVProvider):
    """Settings: "languages" (catalogue.LANGUAGES), "older" (also films for about 12 years and up) and "own" (the
    user's films, as own.read gives them)."""

    name = "archive"
    title = "Internet Archive"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.lang, self.country = "en-US", ""
        self._heard, self._local_only = [], False
        for name, handler in ((BUS + "settings", self.panel_settings), (BUS + "save", self.panel_save),
                              (BUS + "own.list", self.panel_own), (BUS + "own.add", self.panel_own_add),
                              (BUS + "own.remove", self.panel_own_remove)):
            self._hear(name, handler)
        for name in ("ovos.local_only.changed", "ovos.local_only.status.response"):
            self._hear(name, self.handle_local_only)

    def _hear(self, name, handler):
        if self.bus:
            self.bus.on(name, handler)
            self._heard.append((name, handler))

    def handle_local_only(self, message):
        """Emkay's "local only": nothing may leave the device."""
        self._local_only = bool(message.data.get("enabled"))

    def shutdown(self):
        for name, handler in self._heard:
            self.bus.remove(name, handler)

    @staticmethod
    def _today():
        return datetime.date.today()

    @staticmethod
    def _texts(lang):
        folder = Path(__file__).parent / "locale" / lang
        return json.loads(((folder if folder.is_dir() else folder.parent / "en-US") / "tv.json").read_text(encoding="utf-8"))

    def _lineup(self, lang, country):
        """{channel: [film ids]}"""
        self.lang, self.country = lang, country
        languages = self.settings.get("languages")
        lineup = catalogue.lineup(self._today(), lang=lang, country=country, older=bool(self.settings.get("older")),
                                  languages=languages if languages in catalogue.LANGUAGES else "all")
        if self._own_films():                    # whatever the language and age: the user chose them
            lineup[OWN] = list(self._own_films())
        return lineup

    def _own(self):
        return self.settings.get("own") or []

    def _own_films(self):
        """The user's own films, by an id of their own."""
        return {f"{o['item']}/{f['file']}": {**f, "item": o["item"], "by": o["by"], "year": o["year"], "own": True}
                for o in self._own() for f in o["films"]}

    def _programme(self, id_, start):
        f = catalogue.FILMS.get(id_) or self._own_films()[id_]
        item = f.get("item", id_)
        return Programme(start=int(start), end=int(start) + schedule.CARD + f["seconds"], title=f["title"], id=id_, by=f["by"],
                         year=str(f["year"] or ""), licence=self._texts(self.lang)["own"] if f.get("own") else LICENCES[f["basis"]],
                         url=DOWNLOAD.format(film=item, file=quote(f["file"])), mute=bool(f.get("mute")),
                         subtitles=READABLE.format(film=item, file=quote(f["subtitles"])) if "subtitles" in f else "")

    # -- what a provider gives ------------------------------------------------------

    def channels(self, lang, country):
        texts = self._texts(lang)
        return [Channel(id=c, name=texts["channels"][c]["name"], kind=FILMS, sender="Internet Archive",
                        why="Films the user has added, who judges their licence" if c == OWN else
                            "Each film is free to show, with the reason in docs/films.md",
                        says=texts["channels"][c]["names"], site="https://archive.org") for c in self._lineup(lang, country)]

    def programmes(self, channel, start, end, lang):
        films = self._lineup(lang, self.country).get(channel) or []
        rows = [(f, (catalogue.FILMS.get(f) or self._own_films()[f])["seconds"]) for f in films]
        return [self._programme(f, when) for when, f in schedule.programme(channel, rows, start, end)]

    def find(self, said, lang):
        said, found = words(said), []
        for id_ in dict.fromkeys(f for films in self._lineup(lang, self.country).values() for f in films):
            f = catalogue.FILMS.get(id_) or self._own_films()[id_]
            names = [f["title"], *(f["title"].split(":") if ":" in f["title"] else [])]
            names += [re.sub(r"(?i)^(the|a|an) ", "", n.strip()) for n in names]
            sure = max(SequenceMatcher(None, said, words(n)).ratio() for n in names)
            if said and sure >= ALIKE:
                found.append((sure, id_))
        return [self._programme(id_, 0) for _, id_ in sorted(found, key=lambda x: -x[0])]

    # -- its page in the control panel --------------------------------------------------

    def panel_settings(self, message):
        self.bus.emit(message.response({"languages": self.settings.get("languages") or "all", "older": bool(self.settings.get("older"))}))

    def panel_save(self, message):
        d = message.data or {}
        self.settings.update(languages=d.get("languages") if d.get("languages") in catalogue.LANGUAGES else "all", older=d.get("older") is True)
        self._new()
        self.bus.emit(message.response({"saved": True}))

    def _new(self):
        self.save()
        self.changed()

    def panel_own(self, message):
        """The items the user has added."""
        self.bus.emit(message.response({"items": [
            {"id": o["item"], "title": o["title"], "count": len(o["films"]),
             "minutes": round(sum(f["seconds"] for f in o["films"]) / 60) or 1} for o in self._own()]}))

    def panel_own_add(self, message):
        """A link from the user. They say themselves that they have looked at its licence."""
        self.bus.emit(message.response(self._add_own(message.data or {})))

    def _add_own(self, data):
        item = own.item_of(data.get("link"))
        if not item:
            return {"error": "tv_archive.own_bad"}
        if data.get("sure") is not True:
            return {"error": "tv_archive.own_must"}
        if self._local_only:
            return {"error": "tv_archive.own_failed"}
        try:
            found = own.read(item, self._ask_archive(item))
        except Exception as e:  # noqa: BLE001 - offline, or no answer
            LOG.warning(f"no answer about {item}: {e}")
            return {"error": "tv_archive.own_failed"}
        if not found["films"]:
            return {"error": "tv_archive.own_none"}
        self.settings["own"] = [o for o in self._own() if o["item"] != item] + [found]
        self._new()
        return {"added": len(found["films"])}

    @staticmethod
    def _ask_archive(item):
        import requests
        answer = requests.get(own.METADATA.format(item=item), timeout=15)
        answer.raise_for_status()
        return answer.json()

    def panel_own_remove(self, message):
        item = (message.data or {}).get("id")
        left = [o for o in self._own() if o["item"] != item]
        self.bus.emit(message.response({"removed": len(left) < len(self._own())}))
        self.settings["own"] = left
        self._new()
