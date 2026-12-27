"""The user's own films: a link to an item at the Internet Archive becomes
films for the "My films" channel. A series that is one item there becomes one
film per episode. Whether they may be watched is for the user to judge; the
skill only finds the files."""
import re

#: https://archive.org/details/<item>, and the other addresses an item has
LINK = re.compile(r"^https?://(?:www\.)?archive\.org/(?:details|download|embed)/([A-Za-z0-9][\w.\-]{1,100})(?:[/?#].*)?$")
METADATA = "https://archive.org/metadata/{item}"
#: what the archive adds to the name of a file it has made from a video
MADE = re.compile(r"(\.ia|_512kb|_edit)$")
#: at most this many films from one item
MOST = 100


def item_of(link):
    """The item a link points to, or None."""
    found = LINK.match((link or "").strip())
    return found.group(1) if found else None


def _seconds(length):
    try:
        total = 0.0
        for part in str(length or 0).split(":"):
            total = total * 60 + float(part)
        return int(total)
    except ValueError:
        return 0


def _first(value):
    return str((value[0] if value else "") if isinstance(value, list) else value or "")


def _fit(f):
    """How well a file suits a screen: H.264 made for the web first, then a moderate size."""
    height = int(f["height"]) if str(f.get("height") or "").isdigit() else 0
    return str(f.get("format", "")).lower().startswith("h.264"), 0 < height <= 720, height if height <= 720 else -height


def read(item, metadata):
    """What the archive says about an item -> {"item", "title", "by", "year", "films": [{"file", "title",
    "seconds"}]}. Each video has several files there; the one that suits a browser is taken. No films: none a
    browser can play."""
    about = metadata.get("metadata") or {}
    videos = {}
    if not metadata.get("is_dark") and not about.get("access-restricted-item"):
        for f in metadata.get("files") or []:
            if f.get("name", "").lower().endswith(".mp4") and _seconds(f.get("length")) > 0:
                stem = (_first(f.get("original")) or f["name"]).rsplit(".", 1)[0]
                videos.setdefault(MADE.sub("", stem), []).append(f)
    title = _first(about.get("title")) or item
    films = []
    for video in sorted(videos)[:MOST]:
        f = max(videos[video], key=_fit)
        name = video.rsplit("/", 1)[-1].replace("_", " ")
        films.append({"file": f["name"], "seconds": _seconds(f["length"]),
                      "title": title if len(videos) == 1 else _first(f.get("title")) or name})
    return {"item": item, "title": title, "by": _first(about.get("creator")), "year": _first(about.get("year")), "films": films}
