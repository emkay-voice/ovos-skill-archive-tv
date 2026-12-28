# <img src='https://raw.githubusercontent.com/emkay-voice/ovos-tv-provider-archive/main/icon.png' card_color='#B71C1C' width='50' height='50' style='vertical-align:bottom'/> Archive TV

Old television with channels: cartoons, space, trains, silent comedy and the first films ever made,
from the [Internet Archive](https://archive.org). You don't pick a film, you turn on a channel and see
what is on. A provider for [ovos-media-provider-tv](https://github.com/emkay-voice/ovos-media-provider-tv).
Made for [Emkay](https://emkay.ai), works on any OpenVoiceOS with a screen that shows web pages.

"Play …" works with that alone. [ovos-skill-tv](https://github.com/emkay-voice/ovos-skill-tv) adds the rest of a television: "show …", "next channel", what is on, and other rooms.

This is an alpha.

## Examples

- "Turn on the TV channels", "next channel"
- "Show the cartoon channel", "switch to the space channel"
- "What is on the space channel?"
- "Play A Is for Atom", "play the film Big Buck Bunny" – one film from the start ([below](#one-film-again))

This was the skill ovos-skill-archive-tv until 0.1.0a4. It is now a provider, so the television can have other channels beside these.

## The channels

| | Channel | |
|---|---|---|
| 1 | Cartoons | Felix the Cat, Balloon Land, The Brave Tin Soldier … |
| 2 | Open films | Big Buck Bunny, Caminandes and more from the Blender studio |
| 3 | Animals and nature | kittens, birds of prey, volcanoes, a raindrop's journey |
| 4 | Space | NASA: the Moon, Mars and a tour of the space station |
| 5 | The Earth from space | calm views from the space station, without sound |
| 6 | How it works | how a differential, a telephone or a helicopter works, from the 1930s on |
| 7 | Trains and planes | |
| 8 | Back in the fifties | how to behave at the table and on a date, in 1950 |
| 9 | The future, as they saw it | kitchens and motorways of tomorrow, from 1940 to 1964 |
| 10 | Silent comedy | Buster Keaton |
| 11 | The first cinema | Méliès, Gertie the Dinosaur, the Lumière factory |
| 12 | Danish silent films | Himmelskibet, Verdens Undergang, Afgrunden |
| 13 | Christmas | only from 25 November to 6 January |
| | [My films](#films-of-your-own) | what you have added yourself |

Every film is in [docs/films.md](https://github.com/emkay-voice/ovos-tv-provider-archive/blob/main/docs/films.md).
The old teaching films are fun and tell something about their time – they are no advice about health, manners or safety today.

## How it works

**No server.** What is on is worked out from the clock: each channel shuffles its films for every
round, but by the round's number and not by chance. Every device with the same settings shows the same
film at the same moment.

The channels need a device with a right clock and a screen that plays H.264 video.

## Languages and subtitles

- **The films** are mostly American, so what is said is in English. That is fine for a cartoon – but
  you can choose *my language, and films without words*, or *only films without words*.
- **Subtitles**: the Internet Archive has made them by machine, in English, for most of the teaching
  and advertising films. They have mistakes. In a browser with a translator of its own (`Translator`, in
  Chrome and Edge on a computer) they are put into your language on the device; tap the
  subtitles button once, so the browser may fetch the language. Elsewhere they stay English. The cartoons have none.
- **The channels** have names in Catalan, Danish, Dutch, English, French, Galician, German, Italian, Norwegian
  (bokmål), Portuguese (Brazil and Portugal), Spanish, Swedish and Basque. Everything except English and
  Danish is machine translated and not checked by native speakers – corrections are very welcome.

## Settings

In the control panel (Archive TV):

- **Films in these languages** – all languages (to begin with), my language and films without words, or only films without words.
- **Also show films for about 12 years and up** – off to begin with. We looked through stills from every film,
  not every minute of it, and left out those with racist caricatures that we found. They are still
  films from another time.

## Without the control panel

This provider's settings are in the television's file, `~/.config/mycroft/media_providers/tv.json`,
under `providers` → `archive`:

| Setting | Default | What it does |
|---|---|---|
| `languages` | `"all"` | Films in these languages: `"all"`, `"mine"` (your language, and films without words) or `"none"` (only films without words) |
| `older` | `false` | Also show films for about 12 years and up |
| `own` | `[]` | Your own films, one entry for each item at archive.org: `{"item": …, "title": …, "by": …, "year": …, "films": [{"file": …, "title": …, "seconds": …}]}`. `item` is the last part of its address, and `file` an `.mp4` in it. You judge the licence yourself |

For example, only films in your own language or without words:

```json
{
  "providers": {
    "archive": {
      "languages": "mine"
    }
  }
}
```

Make the file if it isn't there. If it is, add your lines inside its `{ }` and keep the rest. If there already is
a `providers` part, put this provider's part inside it. Restart OpenVoiceOS afterwards.

To turn the provider off, write its name in `off` in the same file:
[ovos-media-provider-tv](https://github.com/emkay-voice/ovos-media-provider-tv#without-the-control-panel).

## Why the films are free

Being on the Internet Archive doesn't make a film free: anyone can upload, and what the uploader
wrote about its licence is not checked. So this never searches the archive. Its own channels show only the films in
[films.json](https://github.com/emkay-voice/ovos-tv-provider-archive/blob/main/films.json), and each says on what ground:

| Ground | |
|---|---|
| `cc` | its makers gave it a Creative Commons licence |
| `gov` | made by the United States government, NASA too |
| `life` | the people behind it died more than 70 years ago |
| `us` | an American film whose copyright has run out in the United States: published more than 95 years ago, not renewed, or marked public domain by the archive that holds it. The EU then counts it as free too, by the rule of the shorter term ([directive 2006/116/EC](https://eur-lex.europa.eu/eli/dir/2006/116/oj), article 7) |

- **In Germany** the `us` films are left out: a treaty with the United States from 1892 can keep them protected there.
  It goes by the location in the device's settings.
- **Silent films** play without sound, since the music people have put to them is often new and not free.
- For the cartoons, that the copyright was not renewed is what the lists of public-domain cartoons say; we have not looked each one up in the copyright records.
- This is our best judgement, not legal advice. Think a film shouldn't be here?
  [Say so](https://github.com/emkay-voice/ovos-tv-provider-archive/issues) and it is taken out.

Archive TV is not made by or connected with the Internet Archive. It is a library that lives on
[donations](https://archive.org/donate).

## One film again

A channel is television: you see what is on. To see a film you remember once more, ask for it by name: "play Big
Buck Bunny". It then plays from the start, and "pause" and "stop" work as with everything else. The names are in
[docs/films.md](https://github.com/emkay-voice/ovos-tv-provider-archive/blob/main/docs/films.md) and on the card before each film.
The films you added yourself can be asked for too. It is the same hand-picked films, not a search of the whole archive.

## Films of your own

In the control panel (Archive TV → My films) you can put in the address of a film or a series at the
Internet Archive, like `https://archive.org/details/…`. It gets a channel of its own, *My films*; a series that is
one item there becomes one film per episode. Say "show my own channel".

**You judge the licence yourself**, and the page asks you to say that you have. Many
well-known films and series are on the archive without being free. *Nu, pogodi!* (the wolf and the hare, from 1969) and
*La Linea* (the man on the line, whose maker died in 2007) are two that people ask for: both can be found there, some
copies even marked as free by those who uploaded them, and both are still protected. That is why they are not included,
and why we don't link to them.

Two that are free, to try it with:

- [Sprite Fright](https://archive.org/details/sprite-fright) – from the Blender Studio, CC BY 4.0. Funny and a bit gory, not for the smallest.
- [Duck and Cover](https://archive.org/details/DuckandC1951) – Bert the Turtle teaches American schoolchildren about the atom bomb in 1951. Marked public domain by Prelinger Archives.

What you add is kept in the television's settings on the device. It is shown whatever the language and age settings say.

## Privacy

The films come straight from archive.org to the screen, so the archive sees the device's internet address and which
film it plays. Nothing else is sent, and nothing at all until the television is on or you add a film of your own. When Emkay keeps to the
device ("local only"), it stays off.

## A new film

Add it to `films.json` with its file, length, ground and why, and to a channel; then run
`python tools/films_md.py`. `python tools/check_films.py` asks the archive whether every film
is still there; a workflow does it every Monday.

## Tags

#television #films #cartoons #internetarchive #publicdomain #nasa #emkay

## Questions and ideas

Ask, share an idea or show what you made in [Store & Skills](https://github.com/orgs/emkay-voice/discussions/categories/store-skills) in Emkay's discussions – reading needs no account. Something that doesn't work goes in this repo's [issues](https://github.com/emkay-voice/ovos-tv-provider-archive/issues).

## License

Apache-2.0. Made by [emkay-voice](https://github.com/emkay-voice), maintained by Andreas Lorensen.

That is the provider. The films are their makers' own: most are in the public domain, and those from the Blender
studio are shown under Creative Commons Attribution, with their makers' names on the title card and in
[docs/films.md](https://github.com/emkay-voice/ovos-tv-provider-archive/blob/main/docs/films.md).
