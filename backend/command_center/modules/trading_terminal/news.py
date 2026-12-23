"""Read ForexFactory and CNN Business headlines for macro speculation.

The fetch is limited to two fixed public sources. It never follows a URL from
request data and never places an order. Headline keywords produce a clearly
labeled speculation, not a price forecast.
"""

from __future__ import annotations

import html
import json
import re
import urllib.request
import xml.etree.ElementTree as ET


SOURCES = (
    ("ForexFactory", "https://www.forexfactory.com/calendar", "forexfactory"),
    ("CNN Business", "http://rss.cnn.com/rss/edition.business.rss", "cnn"),
)
USER_AGENT = "DevCommandCenterResearch/1.0 (local read-only research)"
TIMEOUT = 8
MAX_BYTES = 300_000

BULLISH = (
    "rise",
    "risen",
    "surge",
    "gain",
    "gains",
    "rally",
    "bullish",
    "upgrade",
    "positive",
    "record",
    "high",
    "beat",
    "boom",
)
BEARISH = (
    "fall",
    "fallen",
    "drop",
    "slump",
    "selloff",
    "bearish",
    "downgrade",
    "loss",
    "losses",
    "decline",
    "weak",
    "miss",
    "crash",
)


def _fetch(url):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "text/html, application/rss+xml, application/xml"},
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return response.read(MAX_BYTES).decode("utf-8", "replace")


def _clean(fragment):
    text = re.sub(r"<[^>]+>", " ", fragment or "")
    return html.unescape(re.sub(r"\s+", " ", text)).strip()


def _parse_cnn(payload):
    try:
        root = ET.fromstring(payload)
    except ET.ParseError:
        return []
    items = []
    for item in root.iter("item"):
        title = item.findtext("title") or ""
        if not title.strip():
            continue
        items.append(
            {
                "title": _clean(title),
                "link": item.findtext("link") or "",
                "published": item.findtext("pubDate") or "",
            }
        )
    return items


def _matching_index(payload, start, opening, closing):
    depth = 0
    in_string = False
    escaped = False
    for index in range(start, len(payload)):
        char = payload[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        elif char == '"':
            in_string = True
        elif char == opening:
            depth += 1
        elif char == closing:
            depth -= 1
            if depth == 0:
                return index
    return -1


def _parse_forexfactory(payload):
    """Read the event arrays embedded in the ForexFactory calendar page."""
    events = []
    region_start = payload.find("window.calendarComponentStates")
    region = payload[region_start:] if region_start >= 0 else payload
    for match in re.finditer(r'"events"\s*:\s*\[', region):
        start = match.end() - 1
        end = _matching_index(region, start, "[", "]")
        if end < 0:
            continue
        try:
            items = json.loads(region[start:end + 1])
        except json.JSONDecodeError:
            items = []
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            name = item.get("name") or item.get("soloTitle") or ""
            if not name:
                continue
            events.append(
                {
                    "title": str(name),
                    "date": _clean(str(item.get("date") or "")),
                    "impact": _clean(str(item.get("impactName") or "")),
                    "forecast": _clean(str(item.get("forecast") or "")),
                }
            )
        if len(events) >= 50:
            break
    if events:
        return events[:50]

    titles = re.findall(
        r'class="[^"]*calendar__event_title[^"]*"[^>]*>(.*?)</',
        payload,
        flags=re.I | re.S,
    )
    return [
        {"title": _clean(title), "date": "", "impact": "", "forecast": ""}
        for title in titles
        if _clean(title)
    ]


def _bias(items):
    score = 0
    for item in items:
        text = (item.get("title") or "").lower()
        score += sum(1 for word in BULLISH if word in text)
        score -= sum(1 for word in BEARISH if word in text)
    if score > 0:
        bias = "bullish"
    elif score < 0:
        bias = "bearish"
    else:
        bias = "neutral"
    confidence = "low" if len(items) < 3 else "medium"
    return {
        "bias": bias,
        "score": score,
        "confidence": confidence,
        "speculation": {
            "bias": bias,
            "horizon": "next 1-5 sessions",
            "confidence": confidence,
            "caveat": "Headline keyword heuristic; not a price forecast or execution signal.",
        },
    }


def fetch_news(limit=8):
    """Fetch both fixed sources and return readable items plus a speculative bias."""
    sources = []
    items = []
    per_source = max(1, int(limit) // len(SOURCES))
    for name, url, kind in SOURCES:
        try:
            payload = _fetch(url)
            parsed = _parse_cnn(payload) if kind == "cnn" else _parse_forexfactory(payload)
            if parsed:
                sources.append({"source": name, "state": "ok", "items": len(parsed)})
                items.extend({**item, "source": name} for item in parsed[:per_source])
            else:
                sources.append(
                    {"source": name, "state": "unavailable", "items": 0, "note": "No readable items returned."}
                )
        except Exception as error:
            sources.append(
                {
                    "source": name,
                    "state": "unavailable",
                    "items": 0,
                    "note": f"{type(error).__name__}"[:200],
                }
            )

    limit = max(1, int(limit))
    items = items[:limit]
    bias = _bias(items)
    return {
        "state": "ok" if items else "unavailable",
        "items": items,
        "sources": sources,
        **bias,
        "note": "Keyword heuristic over headlines; not a price forecast or execution signal.",
    }