"""Collects items from the feeds listed in feeds.json and writes data/feed.json.
Uses only the Python standard library. One failing source never stops the others."""
import json, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

PER_FEED = 15
HEAD = {"User-Agent": "Mozilla/5.0 (personal India Intelligence reader)"}

def is_english(text):
    """False if the text contains Devanagari (Hindi) or other non-Latin letters."""
    return not any(ord(c) > 0x024F and c.isalpha() for c in text)

def tag(e):
    return e.tag.split("}")[-1]

def child_text(e, name):
    for c in e:
        if tag(c) == name:
            return (c.text or "").strip()
    return ""

def atom_link(e):
    for c in e:
        if tag(c) == "link" and c.get("href"):
            return c.get("href")
    return ""

def to_iso(s):
    if not s:
        return ""
    try:
        return parsedate_to_datetime(s).astimezone(timezone.utc).isoformat()
    except Exception:
        try:
            return datetime.fromisoformat(s.replace("Z", "+00:00")).isoformat()
        except Exception:
            return ""

def parse(xml_bytes):
    root = ET.fromstring(xml_bytes)
    out = []
    for e in root.iter():
        if tag(e) in ("item", "entry"):
            link = child_text(e, "link") or atom_link(e)
            date = child_text(e, "pubDate") or child_text(e, "updated") or child_text(e, "published")
            title = child_text(e, "title")
            if title and is_english(title) and link.startswith(("http://", "https://")):
                out.append({"title": title, "link": link, "date": to_iso(date)})
    return out

items, status = [], []
for f in json.load(open("feeds.json", encoding="utf-8")):
    try:
        req = urllib.request.Request(f["url"], headers=HEAD)
        data = urllib.request.urlopen(req, timeout=25).read()
        got = parse(data)
        got.sort(key=lambda x: x["date"], reverse=True)
        for g in got[:PER_FEED]:
            g.update(p=f["p"], source=f["name"])
            items.append(g)
        status.append({"name": f["name"], "ok": True, "count": min(len(got), PER_FEED)})
    except Exception as ex:
        status.append({"name": f["name"], "ok": False, "error": str(ex)[:120]})

items.sort(key=lambda x: x["date"], reverse=True)
json.dump({"updated": datetime.now(timezone.utc).isoformat(), "items": items, "status": status},
          open("data/feed.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(sum(s["ok"] for s in status), "of", len(status), "sources OK;", len(items), "items")
