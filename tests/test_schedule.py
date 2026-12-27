"""What is on, by the clock."""
import datetime

import pytest
from conftest import NOON

from ovos_tv_provider_archive import catalogue, schedule

FILMS = [("a", 100), ("b", 200), ("c", 300), ("d", 400)]


def test_it_has_no_holes_and_no_overlaps():
    plan = schedule.programme("x", FILMS, NOON, NOON + 86400)
    assert plan[0][0] <= NOON < plan[1][0] and plan[-1][0] < NOON + 86400
    for (when, film), (after, _) in zip(plan, plan[1:]):
        assert after - when == dict(FILMS)[film] + schedule.CARD


def test_everyone_sees_the_same_whenever_they_turn_it_on():
    early = schedule.programme("x", FILMS, NOON, NOON + 9000)
    late = schedule.programme("x", FILMS, NOON + 5000, NOON + 9000)
    assert late == early[-len(late):]


def test_the_order_changes_but_every_film_comes_each_round():
    rounds = [schedule.order("x", FILMS, n) for n in range(30)]
    assert all(sorted(r) == FILMS for r in rounds)
    assert len({tuple(r) for r in rounds}) > 5


def test_no_film_twice_in_a_row():
    plan = [film for _, film in schedule.programme("x", FILMS, NOON, NOON + 10 * 86400)]
    assert all(a != b for a, b in zip(plan, plan[1:]))


def test_an_empty_channel():
    assert schedule.programme("x", [], NOON, NOON + 100) == []


def test_christmas_is_only_on_around_christmas():
    day = datetime.date
    assert catalogue.in_season("christmas", day(2026, 12, 27)) and catalogue.in_season("christmas", day(2027, 1, 6))
    assert not catalogue.in_season("christmas", day(2027, 1, 7)) and not catalogue.in_season("christmas", day(2026, 7, 1))


def test_american_films_are_left_out_in_germany():
    here = catalogue.lineup(datetime.date(2026, 7, 1), country="DK")
    there = catalogue.lineup(datetime.date(2026, 7, 1), country="de")
    assert "cartoons" in here and "cartoons" not in there and "slapstick" not in there
    assert there["space"] == here["space"] and there["openfilms"] == here["openfilms"]
    assert all(catalogue.FILMS[f]["basis"] != "us" for films in there.values() for f in films)


@pytest.mark.parametrize("languages, wanted", [("mine", {"", "da"}), ("none", {""})])
def test_films_by_language(languages, wanted):
    lineup = catalogue.lineup(datetime.date(2026, 7, 1), lang="da-DK", country="DK", languages=languages, older=True)
    assert {catalogue.FILMS[f]["lang"] for films in lineup.values() for f in films} == wanted


def test_films_for_older_ones_must_be_asked_for():
    young = catalogue.films("openfilms")
    assert "BigBuckBunny_124" in young and "Sintel" not in young
    assert "Sintel" in catalogue.films("openfilms", older=True)
