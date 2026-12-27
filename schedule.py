"""What is on, when: worked out from the clock, so there is no server.

Each channel plays its films one after the other, day and night. The order is
shuffled for every round, but by the round's number and not by chance: every
device with the same films and the same clock shows the same thing at the same
moment. Nothing here knows about OpenVoiceOS or the screen.
"""
import hashlib

#: every film has its title card for this long first (seconds)
CARD = 10


def order(channel, films, number):
    """The films' order in round `number`: (id, seconds) pairs, shuffled."""
    def shuffled(n):
        return sorted(films, key=lambda f: hashlib.sha256(f"{channel}:{n}:{f[0]}".encode()).hexdigest())

    out = shuffled(number)
    # not the film that ended the last round once more
    if len(out) > 2 and out[0] == shuffled(number - 1)[-1]:
        out[0], out[1] = out[1], out[0]
    return out


def programme(channel, films, start, until):
    """[(when, id), ...] from the film that is on at `start` up to `until`
    (seconds since 1970). `when` is where its title card begins."""
    if not films:
        return []
    round_seconds = sum(seconds + CARD for _, seconds in films)
    number = int(start // round_seconds)
    when, out = number * round_seconds, []
    while when < until:
        for film, seconds in order(channel, films, number):
            if when + seconds + CARD > start and when < until:
                out.append((when, film))
            when += seconds + CARD
        number += 1
    return out
