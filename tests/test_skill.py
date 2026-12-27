"""The skill on a fake bus: channels, stepping aside, coming back, settings."""
import json

import pytest
from ovos_bus_client.message import Message


def say(text):
    return Message("test", {"utterance": text})


def params(page):
    return json.loads(page.split("const PARAMS = ", 1)[1].split(";\n", 1)[0])


def ask(skill, name, **data):
    answers = []
    skill.bus.on(f"ovos.archive_tv.{name}.response", lambda m: answers.append(m.data))
    skill.bus.emit(Message(f"ovos.archive_tv.{name}", data))
    return answers[0]


def back(skill):
    """The time until it comes back passes."""
    timer = skill._back
    assert timer and not timer.cancelled
    timer.fn()


def test_it_turns_on_at_the_first_channel(skill):
    skill.handle_start(say("show archive tv"))
    p = params(skill.pages[0])
    assert p["channel"] == "cartoons" and p["channels"][0]["name"] == "Cartoons" and p["subtitles"] is True
    assert "christmas" in [c["id"] for c in p["channels"]]
    for channel in p["channels"]:
        assert len(channel["plan"]) > 2 and channel["plan"][0][0] <= skill._now() < channel["plan"][1][0]
        assert all(p["films"][film]["url"].startswith("https://archive.org/download/") for _, film in channel["plan"])


@pytest.mark.parametrize("text, channel", [("show the cartoon channel", "cartoons"), ("space channel", "space"),
                                           ("switch to the silent film channel", "firstcinema"),
                                           ("put on the danish film channel", "danish")])
def test_a_channel_by_name(skill, text, channel):
    skill.handle_watch(say(text))
    assert params(skill.pages[0])["channel"] == channel and skill.said == []


def test_next_and_previous(skill):
    skill.handle_next(say("next channel"))
    assert skill._channel == "cartoons"
    skill.handle_next(say("next channel"))
    assert skill._channel == "openfilms"
    skill.handle_previous(say("previous channel"))
    skill.handle_previous(say("previous channel"))
    assert skill._channel == "christmas"                # round to the last one


def test_the_channel_changed_on_the_screen_is_remembered(skill):
    skill.handle_start(say("show archive tv"))
    skill.bus.emit(Message(f"{skill.skill_id}.channel", {"channel": "space"}))
    skill.handle_next(say("next channel"))
    assert skill._channel == "earth"


@pytest.mark.parametrize("name", ["recognizer_loop:wakeword", "recognizer_loop:utterance", "ovos.utterance.handle", "speak"])
def test_it_steps_aside_and_comes_back(skill, name):
    skill.handle_start(say("show archive tv"))
    skill.bus.emit(Message(name, {"utterance": "x"}))
    assert skill.released == 1 and skill.can_stop()      # aside, but still on
    back(skill)
    assert len(skill.pages) == 2 and skill._shown


def test_the_sentence_that_turned_it_on_comes_late(skill):
    """In a browser the skill hears the sentence itself after it has been answered."""
    late = Message("recognizer_loop:utterance", {"utterances": ["Show the cartoon channel"]})
    skill.handle_watch(Message("x", {"utterance": "show the cartoon channel", "utterances": ["show the cartoon channel"]}))
    skill.bus.emit(late)
    assert skill._shown and skill.released == 0
    skill.bus.emit(Message("recognizer_loop:utterance", {"utterances": ["what time is it"]}))
    assert not skill._shown


def test_it_waits_while_the_assistant_speaks(skill):
    skill.handle_start(say("show archive tv"))
    skill.bus.emit(Message("recognizer_loop:audio_output_start"))
    skill.bus.emit(Message("speak", {"utterance": "x"}))
    back(skill)
    assert len(skill.pages) == 1
    skill.bus.emit(Message("recognizer_loop:audio_output_end"))
    back(skill)
    assert len(skill.pages) == 2


def test_stop_while_it_is_aside(skill):
    skill.handle_start(say("show archive tv"))
    skill.bus.emit(Message("recognizer_loop:wakeword"))
    waiting = skill._back
    assert skill.stop() is True and waiting.cancelled and not skill.can_stop()
    waiting.fn()                                         # too late: it stays off
    assert len(skill.pages) == 1 and skill.stop() is False


def test_a_skill_that_keeps_the_screen_turns_it_off(skill):
    skill.handle_start(say("show archive tv"))
    skill.bus.emit(Message("gui.page.show", {"__from": "game", "__idle": True}))
    assert not skill.can_stop() and skill.released == 0  # nothing of ours to take off any more


def test_a_passing_page_is_waited_for(skill):
    skill.handle_start(say("show archive tv"))
    skill.bus.emit(Message("gui.page.show", {"__from": "weather", "__idle": 25}))
    assert skill.can_stop() and skill._back.seconds == 25


def test_one_thing_plays_at_a_time(skill):
    skill.handle_start(say("show archive tv"))
    skill.bus.emit(Message("ovos.common_play.player.state", {"state": 1}))
    assert not skill.can_stop()


def test_local_only(skill):
    skill.handle_start(say("show archive tv"))
    skill.bus.emit(Message("ovos.local_only.changed", {"enabled": True}))
    assert not skill.can_stop()
    skill.handle_start(say("show archive tv"))
    assert len(skill.pages) == 1 and "internet" in skill.said[0]
    skill.bus.emit(Message("ovos.local_only.changed", {"enabled": False}))
    skill.handle_start(say("show archive tv"))
    assert len(skill.pages) == 2


def test_a_new_page_before_the_programme_runs_out(skill):
    from ovos_skill_archive_tv import AHEAD, RENEW
    skill.handle_start(say("show archive tv"))
    assert skill._renew.seconds == RENEW < AHEAD
    skill._renew.fn()
    assert len(skill.pages) == 2


def test_whats_on(skill):
    skill.handle_whats_on(say("what is on archive tv"))
    p = params(skill.pages[0])
    plan = p["channels"][0]["plan"]
    assert p["guide"] is True
    assert skill.said == [f"Cartoons is showing {p['films'][plan[0][1]]['title']}. Next is {p['films'][plan[1][1]]['title']}."]


def test_settings_by_voice(skill):
    skill.handle_my_language(say("only films in my language"))
    skill.handle_subtitles_off(say("subtitles off"))
    assert skill.settings["languages"] == "mine" and skill.settings["subtitles"] is False
    skill.handle_all_languages(say("all languages"))
    skill.handle_subtitles_on(say("subtitles on"))
    assert skill.settings["languages"] == "all" and skill.settings["subtitles"] is True and len(skill.said) == 4


def test_a_channel_that_is_not_on(skill):
    skill.settings["languages"] = "none"
    skill.handle_watch(say("show the fifties channel"))
    assert skill.pages == [] and "Back in the fifties" in skill.said[0]


def test_the_list(skill):
    skill.handle_list(say("which channels"))
    assert "Cartoons, " in skill.said[0] and " and Christmas" in skill.said[0]


def test_the_control_panel(skill):
    answer = ask(skill, "channels")
    assert answer["items"][0]["id"] == "cartoons" and answer["items"][0]["now"] and answer["shown"] is None
    assert ask(skill, "show", id="space") == {"shown": "space"}
    assert ask(skill, "show", id="nope")["error"]
    assert ask(skill, "hide") == {"hidden": True}


def test_nothing_in_the_page_ends_its_script(skill):
    skill.handle_start(say("show archive tv"))
    assert skill.pages[0].count("</script>") == 1
