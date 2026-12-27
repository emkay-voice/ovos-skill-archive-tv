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

"""Archive TV: old television, with channels, from the Internet Archive.

Cartoons, space, trains, the first films ever made: each channel plays its
films day and night, and what is on is worked out from the clock, so every
device shows the same without a server. Only films we have chosen, and that
are free to show. Say something, and the television steps aside; afterwards it
is back, where the film has got to. Made for Emkay, works on any OpenVoiceOS
with a screen that shows web pages. See README.md.
"""
import datetime
import json
import threading
import time
from pathlib import Path
from urllib.parse import quote

from ovos_bus_client.message import Message
from ovos_bus_names import add_event_both, is_name
from ovos_utils import classproperty
from ovos_utils.process_utils import RuntimeRequirements
from ovos_workshop.decorators import intent_handler
from ovos_workshop.skills import OVOSSkill

from . import catalogue, own, schedule

BUS = "ovos.archive_tv."
DEFAULTS = {
    "languages": "all",     # catalogue.LANGUAGES
    "subtitles": True,
    "older": False,         # also films for about 12 years and up
    "own": [],              # the user's own films, as own.read gives them
}
#: the page gets what is on this far ahead, and a new page before it runs out (seconds)
AHEAD = 12 * 3600
RENEW = 11 * 3600
#: the channel with the user's own films
OWN = "own"
#: after someone has spoken, the television comes back when it has been quiet this long (seconds)
QUIET = 8
#: seconds in which the sentence that was just answered may still be heard as one
ANSWERED = 20
#: what someone talking to the assistant sounds like on the bus
TALK = ("recognizer_loop:wakeword", "recognizer_loop:record_begin", "recognizer_loop:utterance", "speak")
LICENCES = {"cc": "Creative Commons", "gov": "Public domain", "life": "Public domain", "us": "Public domain"}
DOWNLOAD = "https://archive.org/download/{film}/{file}"
#: the same files, but a page may read them (subtitles)
READABLE = "https://archive.org/cors/{film}/{file}"


class ArchiveTVSkill(OVOSSkill):

    @classproperty
    def runtime_requirements(self):
        return RuntimeRequirements(
            internet_before_load=False, network_before_load=False,
            requires_internet=True, requires_network=True,
            no_internet_fallback=False, no_network_fallback=False)

    def __init__(self, *args, **kwargs):
        self._now = time.time                    # the tests use their own
        self._on = False                         # the television is on
        self._shown = False                      # ... and on the screen (not stepped aside)
        self._channel = None                     # the channel on, or last on
        self._speaking = False
        self._answered = ([], 0)
        self._local_only = False
        self._back = None                        # the timer that brings it back
        self._renew = None                       # the timer for a new page
        self._lock = threading.RLock()
        super().__init__(*args, **kwargs)

    def initialize(self):
        for msg_type in TALK:
            add_event_both(self, msg_type, self.handle_talk)      # and its ovos.* name, once
        add_event_both(self, "recognizer_loop:audio_output_start", self.handle_speaking)
        add_event_both(self, "recognizer_loop:audio_output_end", self.handle_spoken)
        self.add_event("gui.page.show", self.handle_page)
        self.add_event("ovos.common_play.player.state", self.handle_player_state)
        for msg_type in ("ovos.local_only.changed", "ovos.local_only.status.response"):
            self.add_event(msg_type, self.handle_local_only)
        self.gui.register_handler("channel", self.handle_screen_channel)
        self.gui.register_handler("subtitles", self.handle_screen_subtitles)
        for msg_type, handler in (("channels", self.handle_panel_channels),
                                  ("show", self.handle_panel_show),
                                  ("hide", self.handle_panel_hide),
                                  ("own.list", self.handle_panel_own),
                                  ("own.add", self.handle_panel_own_add),
                                  ("own.remove", self.handle_panel_own_remove)):
            self.add_event(BUS + msg_type, handler)
        self.bus.emit(Message("ovos.local_only.status"))

    def shutdown(self):
        for timer in (self._back, self._renew):
            if timer:
                timer.cancel()
        super().shutdown()

    # -- settings and texts -------------------------------------------------

    def _flag(self, key):
        value = self.settings.get(key, DEFAULTS[key])
        if isinstance(value, str):
            return value.strip().lower() not in ("false", "0", "no", "off", "")
        return bool(value)

    def _languages(self):
        value = self.settings.get("languages", DEFAULTS["languages"])
        return value if value in catalogue.LANGUAGES else DEFAULTS["languages"]

    def _set(self, key, value):
        self.settings[key] = value
        self.settings.store()

    def _texts(self):
        return self.resources.load_json_file("tv.json")

    def _say(self, key, **values):
        self.speak(self._texts()["say"][key].format(**values))

    def _country(self):
        """Where the device is, as "DK": some films are not free in every
        country. Not known: the language's own country."""
        city = (self.location or {}).get("city") or {}
        code = ((city.get("state") or {}).get("country") or {}).get("code") or ""
        return code or self.lang.split("-")[-1]

    def _lineup(self):
        today = datetime.datetime.fromtimestamp(self._now()).date()
        lineup = catalogue.lineup(today, lang=self.lang, country=self._country(),
                                  languages=self._languages(), older=self._flag("older"))
        mine = list(self._own_films())
        if mine:                                 # whatever the language and age: the user chose them
            lineup[OWN] = mine
        return lineup

    def _own(self):
        return self.settings.get("own") or DEFAULTS["own"]

    def _own_films(self):
        """The user's own films, by an id of their own."""
        return {f"{o['item']}/{f['file']}": {**f, "item": o["item"], "by": o["by"], "year": o["year"], "own": True}
                for o in self._own() for f in o["films"]}

    def _info(self, film):
        return catalogue.FILMS.get(film) or self._own_films()[film]

    # -- what is on ------------------------------------------------------------

    def _plan(self, channel, films, seconds):
        now = self._now()
        return schedule.programme(channel, [(f, self._info(f)["seconds"]) for f in films], now, now + seconds)

    def _params(self, guide=False):
        """Everything the page needs to run by itself for AHEAD seconds."""
        texts, lineup = self._texts(), self._lineup()
        films, number, channels = [], {}, []
        for place, (channel, shown) in enumerate(lineup.items(), 1):
            plan = []
            for when, film in self._plan(channel, shown, AHEAD):
                if film not in number:
                    number[film] = len(films)
                    films.append(self._film(film, texts["screen"]["own"]))
                plan.append([when, number[film]])
            channels.append({"id": channel, "number": place, "name": texts["channels"][channel]["name"], "plan": plan})
        return {"channels": channels, "films": films, "channel": self._channel, "card": schedule.CARD,
                "text": texts["screen"], "lang": self.lang, "subtitles": self._flag("subtitles"), "guide": guide,
                "hour12": self.config_core.get("time_format", "full") == "half"}

    def _film(self, film, own_words):
        f = self._info(film)
        item = f.get("item", film)
        return {"title": f["title"], "year": f["year"], "by": f["by"], "mute": f.get("mute", False),
                "licence": own_words if f.get("own") else LICENCES[f["basis"]],
                "url": DOWNLOAD.format(film=item, file=quote(f["file"])),
                "subtitles": READABLE.format(film=item, file=quote(f["subtitles"])) if "subtitles" in f else None}

    # -- the television ----------------------------------------------------------

    def _later(self, seconds, fn):
        timer = threading.Timer(seconds, fn)
        timer.daemon = True
        timer.start()
        return timer

    def _watch(self, channel=None, guide=False):
        """Turn it on, at `channel` or where it was last."""
        if self._local_only:
            self._say("local_only")
            return
        lineup = list(self._lineup())
        if channel in lineup:
            self._channel = channel
        elif channel:
            self._say("not_now", channel=self._texts()["channels"][channel]["name"])
            return
        elif self._channel not in lineup:
            self._channel = lineup[0]
        with self._lock:
            self._on = True
            self._put_up(guide)
        self.bus.emit(Message(BUS + "shown", {"channel": self._channel}))

    def _put_up(self, guide=False):
        self._cancel_back()
        self._shown = True
        page = (Path(__file__).parent / "tv.html").read_text(encoding="utf-8")
        # "</" would end the script the parameters stand in
        params = json.dumps(self._params(guide), ensure_ascii=False).replace("</", "<\\/")
        head, rest = page.split("/*PARAMS*/", 1)
        self.gui.show_html(head + params + rest.split("/*END*/", 1)[1], override_idle=True)
        if self._renew:
            self._renew.cancel()
        self._renew = self._later(RENEW, self._new_page)

    def _new_page(self):
        with self._lock:
            if self._shown:
                self._put_up()

    def _turn_off(self):
        with self._lock:
            if not self._on:
                return False
            self._on = self._speaking = False
            self._cancel_back()
            if self._renew:
                self._renew.cancel()
            if self._shown:
                self._shown = False
                self.gui.release()
        self.bus.emit(Message(BUS + "hidden", {}))
        return True

    def _cancel_back(self):
        if self._back:
            self._back.cancel()
            self._back = None

    # -- stepping aside -------------------------------------------------------------

    def _aside(self, seconds=QUIET):
        """Off the screen, and so silent, while someone talks with the
        assistant. It comes back by itself: by then the film has moved on, as
        on any television."""
        with self._lock:
            if not self._on:
                return
            if self._shown:
                self._shown = False
                self.gui.release()
            self._cancel_back()
            self._back = self._later(seconds, self._come_back)

    def _come_back(self):
        with self._lock:
            if not self._on or self._shown:
                return
            if self._speaking:
                self._back = self._later(QUIET, self._come_back)
                return
            self._put_up()

    def _answering(self, message):
        """The sentence we are doing something about. Emkay in a browser has
        one thread, so there we hear it as a sentence only when we are done,
        and it must not take the television off the screen again."""
        self._answered = ([u.lower() for u in message.data.get("utterances") or [message.data.get("utterance") or ""]],
                          time.monotonic() + ANSWERED)

    def _is_answered(self, message):
        said, until = self._answered
        self._answered = ([], 0)
        return time.monotonic() < until and [u.lower() for u in message.data.get("utterances") or []] == said

    def handle_talk(self, message):
        if is_name(message.msg_type, "speak") and message.context.get("skill_id") == self.skill_id and self._shown:
            return                                # our own words over our own picture
        if is_name(message.msg_type, "recognizer_loop:utterance") and self._is_answered(message):
            return
        self._aside()

    def handle_speaking(self, message):
        self._speaking = True

    def handle_spoken(self, message):
        self._speaking = False
        if self._on and not self._shown:
            self._aside()

    def handle_page(self, message):
        """Another skill's page. One that keeps the screen (a game, a workout)
        turns the television off; any other is waited for."""
        if message.data.get("__from") == self.skill_id:
            return
        keep = message.data.get("__idle")
        if keep is True:
            with self._lock:
                self._shown = False               # the screen is the other skill's now
            self._turn_off()
        else:
            self._aside(max(keep, QUIET) if isinstance(keep, (int, float)) else QUIET)

    def handle_player_state(self, message):
        if message.data.get("state") == 1:        # OCP plays something: one thing at a time
            self._turn_off()

    def handle_local_only(self, message):
        """Emkay's "local only": nothing may leave the device, so no films."""
        self._local_only = bool(message.data.get("enabled"))
        if self._local_only:
            self._turn_off()

    def handle_screen_channel(self, message):
        """Somebody changed the channel on the screen."""
        channel = (message.data or {}).get("channel")
        if channel in self._lineup():
            self._channel = channel

    def handle_screen_subtitles(self, message):
        self._set("subtitles", bool((message.data or {}).get("on")))

    # -- what you can say ----------------------------------------------------------

    def _find_channel(self, utterance):
        """The channel an utterance names, with or without its article ("the
        space channel", "space channel"); the longest name wins."""
        utterance = (utterance or "").lower()
        found = []
        for channel, words in self._texts()["channels"].items():
            for name in words["names"]:
                bare = name.lower().split(" ", 1)[-1]
                found += [(len(n), channel) for n in {name.lower(), bare if " " in bare else name.lower()} if n in utterance]
        return max(found)[1] if found else None

    @intent_handler("watch.intent")
    def handle_watch(self, message):
        """"Show the cartoon channel"."""
        self._answering(message)
        self._watch(self._find_channel(message.data.get("utterance")))

    @intent_handler("start.intent")
    def handle_start(self, message):
        """"Show Archive TV"."""
        self._answering(message)
        self._watch()

    def _zap(self, step):
        lineup = list(self._lineup())
        place = lineup.index(self._channel) if self._channel in lineup else -step
        self._watch(lineup[(place + step) % len(lineup)])

    @intent_handler("next.intent")
    def handle_next(self, message):
        self._answering(message)
        self._zap(1)

    @intent_handler("previous.intent")
    def handle_previous(self, message):
        self._answering(message)
        self._zap(-1)

    @intent_handler("whatson.intent")
    def handle_whats_on(self, message):
        """"What is on Archive TV?": the guide, and in words what is on the channel."""
        self._watch(guide=True)
        if not self._on:
            return
        lineup = self._lineup()
        plan = self._plan(self._channel, lineup[self._channel], AHEAD)
        self._say("on_now", channel=self._texts()["channels"][self._channel]["name"],
                  title=self._info(plan[0][1])["title"], next=self._info(plan[1][1])["title"])

    @intent_handler("list.intent")
    def handle_list(self, message):
        texts = self._texts()
        names = [texts["channels"][c]["name"] for c in self._lineup()]
        self._say("list", list=", ".join(names[:-1]) + f" {texts['say']['and']} " + names[-1])

    def _changed(self, key, value, said):
        """A setting changed by voice: say so; the television comes back with it."""
        self._set(key, value)
        self._say(said)

    @intent_handler("subtitles_on.intent")
    def handle_subtitles_on(self, message):
        self._changed("subtitles", True, "subtitles_on")

    @intent_handler("subtitles_off.intent")
    def handle_subtitles_off(self, message):
        self._changed("subtitles", False, "subtitles_off")

    @intent_handler("my_language.intent")
    def handle_my_language(self, message):
        self._changed("languages", "mine", "my_language")

    @intent_handler("all_languages.intent")
    def handle_all_languages(self, message):
        self._changed("languages", "all", "all_languages")

    def can_stop(self, message=None) -> bool:
        """ovos-workshop 8 asks before it stops a skill: only while the television is on."""
        return self._on

    def stop(self):
        return self._turn_off()

    # -- the control panel -----------------------------------------------------------

    def handle_panel_channels(self, message):
        """Every channel that is on here, with what it shows now."""
        texts = self._texts()["channels"]
        items = []
        for channel, films in self._lineup().items():
            film = self._info(self._plan(channel, films, 1)[0][1])
            items.append({"id": channel, "name": texts[channel]["name"], "now": film["title"]})
        self.bus.emit(message.response({"items": items, "shown": self._channel if self._on else None}))

    def handle_panel_show(self, message):
        channel = (message.data or {}).get("id")
        if channel not in self._lineup():
            self.bus.emit(message.response({"error": "unknown channel"}))
            return
        self._watch(channel)
        self.bus.emit(message.response({"shown": self._channel if self._on else None}))

    def handle_panel_hide(self, message):
        self.bus.emit(message.response({"hidden": self._turn_off()}))

    def handle_panel_own(self, message):
        """The items the user has added."""
        self.bus.emit(message.response({"items": [
            {"id": o["item"], "title": o["title"], "count": len(o["films"]),
             "minutes": round(sum(f["seconds"] for f in o["films"]) / 60) or 1} for o in self._own()]}))

    def handle_panel_own_add(self, message):
        """A link from the user. They say themselves that they have looked at its licence."""
        self.bus.emit(message.response(self._add_own(message.data or {})))

    def _add_own(self, data):
        item = own.item_of(data.get("link"))
        if not item:
            return {"error": "archive_tv.own_bad"}
        if data.get("sure") is not True:
            return {"error": "archive_tv.own_must"}
        if self._local_only:
            return {"error": "archive_tv.own_failed"}
        try:
            found = own.read(item, self._ask_archive(item))
        except Exception as e:   # offline, or no answer
            self.log.warning(f"no answer about {item}: {e}")
            return {"error": "archive_tv.own_failed"}
        if not found["films"]:
            return {"error": "archive_tv.own_none"}
        # a new list: changed in place, the settings would not see it
        self._set("own", [o for o in self._own() if o["item"] != item] + [found])
        return {"added": len(found["films"])}

    @staticmethod
    def _ask_archive(item):
        import requests
        answer = requests.get(own.METADATA.format(item=item), timeout=15)
        answer.raise_for_status()
        return answer.json()

    def handle_panel_own_remove(self, message):
        item = (message.data or {}).get("id")
        left = [o for o in self._own() if o["item"] != item]
        self.bus.emit(message.response({"removed": len(left) < len(self._own())}))
        self._set("own", left)
