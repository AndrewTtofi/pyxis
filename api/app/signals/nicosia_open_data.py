"""Real Nicosia Municipality open data (data.gov.cy, CC BY 4.0): squares, commercial streets,
municipal car parks and markets, with coordinates.

The demo always reads the snapshot in api/data/nicosia_open_data.json (fetched 2026-11-27), so it
never depends on Wi-Fi. With CITY_LIVE=true the feeds are fetched again (4-second timeout, cached
for an hour); any failure falls back to the snapshot.
"""

from __future__ import annotations

import html
import math
import os
import re
import time
import xml.etree.ElementTree as ET
from typing import Any

import httpx

from app.data import load_data

SNAPSHOT = "nicosia_open_data.json"
LIVE_TTL_SECONDS = 3600
_live_cache: dict[str, Any] = {"at": 0.0, "data": None}


def live_enabled() -> bool:
    return os.environ.get("CITY_LIVE", "false").strip().lower() in ("1", "true", "yes", "on")


def _parse_feed(xml_text: str) -> list[dict]:
    out = []
    for it in ET.fromstring(xml_text).findall(".//item"):
        name = (it.findtext("title") or "").strip().rstrip(".").strip()
        geo = (it.findtext("geolocation") or "").strip()
        lat = lon = None
        if re.match(r"^-?\d+\.\d+,-?\d+\.\d+$", geo):
            lat, lon = (float(x) for x in geo.split(","))
        out.append(
            {"name_el": name, "lat": lat, "lon": lon, "url": (it.findtext("link") or "").strip()}
        )
    return out


# Nicosia (the merged municipality and the old town around it), for the Waze road closures.
NICOSIA_BOX = (35.12, 35.20, 33.30, 33.42)  # lat min, lat max, lon min, lon max
_EVENT_HEAD = re.compile(
    r"(\d{2})/(\d{2})/(\d{4})(?:\s*-\s*(\d{2})/(\d{2})/(\d{4}))?\s*\((\d{2}:\d{2})\)\s*\|?\s*(.*)"
)


def parse_events(xml_text: str) -> list[dict]:
    """The Municipality's events RSS (Greek). The description starts with
    `dd/mm/yyyy- dd/mm/yyyy (hh:mm) | venue`, then the text."""
    out = []
    for it in ET.fromstring(xml_text).findall(".//item"):
        raw = html.unescape(it.findtext("description") or "")
        text = re.sub(r"\s{2,}", "\n", re.sub(r"<[^>]+>", "  ", raw)).strip()
        m = _EVENT_HEAD.match(text)
        if not m:
            continue
        d1, m1, y1, d2, m2, y2, time_, rest = m.groups()
        start = f"{y1}-{m1}-{d1}"
        venue = rest.split("\n")[0].strip() if rest else ""
        if not venue:
            venue = text.split("\n")[1].strip() if "\n" in text else ""
        out.append(
            {
                "name_el": (it.findtext("title") or "").strip(),
                "start": start,
                "end": f"{y2}-{m2}-{d2}" if y2 else start,
                "time": time_,
                "venue_el": venue[:120],
                "url": (it.findtext("link") or "").strip(),
            }
        )
    return out


_DX = {
    "common": "http://datex2.eu/schema/3/common",
    "location": "http://datex2.eu/schema/3/locationReferencing",
}


def parse_waze(xml_text: str, kinds: tuple[str, ...] = ("ROAD_CLOSED",)) -> list[dict]:
    """Waze alerts (DATEX II v3, National Access Point) of the given types inside Nicosia."""
    out = []
    lat0, lat1, lon0, lon1 = NICOSIA_BOX
    for el in ET.fromstring(xml_text).iter():
        if not el.tag.endswith("trafficElement"):
            continue
        fields: dict[str, str] = {}
        lat = lon = None
        for sub in el.iter():
            tag = sub.tag.rsplit("}", 1)[-1]
            if tag == "comment":
                kind = val = None
                for c in sub:
                    t = c.tag.rsplit("}", 1)[-1]
                    if t == "commentType":
                        kind = (c.text or "").strip()
                    elif t == "value":
                        val = (c.text or "").strip()
                if kind:
                    fields[kind] = val or ""
            elif tag == "latitude":
                lat = float(sub.text or 0)
            elif tag == "longitude":
                lon = float(sub.text or 0)
        if fields.get("type") not in kinds or lat is None or lon is None:
            continue
        if not (lat0 <= lat <= lat1 and lon0 <= lon <= lon1):
            continue
        out.append(
            {
                "type": fields.get("type"),
                "subtype": fields.get("subtype") or None,
                "street": fields.get("street") or None,
                "reported": fields.get("report_time") or None,
                "lat": lat,
                "lon": lon,
            }
        )
    return out


def parse_wrf(text: str) -> list[dict]:
    """Met Department point forecast (TXT columns: Time Temp RH WDIR WSPEED RR SLP)."""
    out = []
    for line in text.splitlines()[2:]:
        p = line.split()
        if len(p) >= 7 and re.match(r"^\d{4}-\d{2}-\d{2}_\d{2}$", p[0]):
            out.append({"time": p[0], "temp_c": float(p[1]), "rain_mm": float(p[5])})
    return out


def parse_nextbike(text: str) -> list[dict]:
    import json

    places = json.loads(text)["countries"][0]["cities"][0]["places"]
    return [
        {
            "name": p["name"],
            "lat": p["lat"],
            "lon": p["lng"],
            "bikes": p.get("bikes", 0),
            "free_racks": p.get("free_racks", 0),
        }
        for p in places
        if p.get("name") and not p.get("bike")
    ]


def _refresh(snapshot: dict) -> dict:
    """The snapshot with each dataset's items replaced by the live feed, where it answers."""
    data = {**snapshot, "datasets": {k: dict(v) for k, v in snapshot["datasets"].items()}}
    live_any = False
    with httpx.Client(timeout=4.0, follow_redirects=True) as client:
        for key in ("commercial_streets", "car_parks", "markets", "squares"):
            ds = data["datasets"].get(key)
            if not ds:
                continue
            try:
                rows = _parse_feed(client.get(ds["feed_url"]).text)
            except (httpx.HTTPError, ET.ParseError):
                continue
            if not rows:
                continue
            english = {i["name_el"]: i["name"] for i in ds["items"]}
            ds["items"] = [
                {**r, "name": english.get(r["name_el"], r["name_el"])}
                for r in rows
                if key != "car_parks" or r["lat"] is not None
            ]
            live_any = True
        for key, parse in (
            ("events", parse_events),
            ("road_closures", parse_waze),
            ("weather_forecast", parse_wrf),
            ("bike_stations", parse_nextbike),
        ):
            ds = data["datasets"].get(key)
            if not ds:
                continue
            try:
                rows = parse(client.get(ds["feed_url"]).text)
            except (httpx.HTTPError, ET.ParseError, ValueError, KeyError, IndexError):
                continue
            if rows:
                ds["items"], ds["fetched"] = rows, time.strftime("%Y-%m-%d")
                live_any = True
    data["live"] = live_any
    return data


def open_data() -> dict:
    snapshot = load_data(SNAPSHOT)
    if not live_enabled():
        return {**snapshot, "live": False}
    now = time.monotonic()
    if _live_cache["data"] is None or now - _live_cache["at"] > LIVE_TTL_SECONDS:
        try:
            _live_cache["data"] = _refresh(snapshot)
        except Exception:  # noqa: BLE001 - never let the city feed break a page
            _live_cache["data"] = {**snapshot, "live": False}
        _live_cache["at"] = now
    return _live_cache["data"]


def find(dataset: str, name_el: str, data: dict | None = None) -> dict | None:
    data = data or open_data()
    for item in data["datasets"].get(dataset, {}).get("items", []):
        if item["name_el"] == name_el:
            return item
    return None


def distance_m(a: tuple[float, float], b: tuple[float, float]) -> int:
    """Great-circle distance in metres (haversine)."""
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return round(2 * 6_371_000 * math.asin(math.sqrt(h)))


def nearest(
    dataset: str, at: tuple[float, float], n: int = 3, data: dict | None = None
) -> list[dict]:
    data = data or open_data()
    rows = [
        {**i, "distance_m": distance_m(at, (i["lat"], i["lon"]))}
        for i in data["datasets"].get(dataset, {}).get("items", [])
        if i.get("lat") is not None
    ]
    return sorted(rows, key=lambda r: r["distance_m"])[:n]


def source(dataset: str, data: dict | None = None) -> dict:
    """Citation for one dataset: title, URL, licence, fetch date, live or snapshot."""
    data = data or open_data()
    ds = data["datasets"][dataset]
    return {
        "title": ds["title"],
        "url": ds["dataset_url"],
        "licence": data["licence"],
        "fetched": data["fetched"],
        "attribution": data["attribution"],
        "live": bool(data.get("live")),
    }
