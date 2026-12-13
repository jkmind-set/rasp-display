"""Lightweight RSS / Atom feed aggregator using stdlib XML parsing + caching."""

from __future__ import annotations

import asyncio
import html
import re
import time
import xml.etree.ElementTree as ET
from typing import Any

import httpx

from backend.config import ConfigStore

TAG_RE = re.compile(r"<[^>]+>")


def _clean_text(text: str | None) -> str:
    if not text:
        return ""
    cleaned = TAG_RE.sub("", html.unescape(text))
    return " ".join(cleaned.split())


def _parse_feed_xml(xml_text: str, source_name: str, max_items: int = 6) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    root = ET.fromstring(xml_text)

    # RSS 2.0: <rss><channel><item>
    channel = root.find("channel")
    if channel is not None:
        for item in channel.findall("item")[:max_items]:
            title = _clean_text(item.findtext("title"))
            link = _clean_text(item.findtext("link"))
            pub = _clean_text(item.findtext("pubDate"))
            if title:
                items.append({"source": source_name, "title": title, "link": link, "published": pub})
        return items

    # Atom: <feed xmlns="http://www.w3.org/2005/Atom"><entry>
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    entries = root.findall("atom:entry", ns) or root.findall("entry")
    for entry in entries[:max_items]:
        title = _clean_text(entry.findtext("atom:title", default=None, namespaces=ns) or entry.findtext("title"))
        link_el = entry.find("atom:link", ns) or entry.find("link")
        link = link_el.attrib.get("href", "") if link_el is not None else ""
        pub = _clean_text(
            entry.findtext("atom:updated", default=None, namespaces=ns)
            or entry.findtext("updated")
        )
        if title:
            items.append({"source": source_name, "title": title, "link": link, "published": pub})
    return items


class FeedService:
    def __init__(self, store: ConfigStore, ttl_seconds: int = 600) -> None:
        self.store = store
        self.ttl_seconds = ttl_seconds
        self._cache: list[dict[str, str]] = []
        self._cached_at: float = 0.0

    async def get_feeds(self) -> dict[str, Any]:
        now = time.time()
        if self._cache and (now - self._cached_at) < self.ttl_seconds:
            return {"ok": True, "items": self._cache, "updated_at": self._cached_at}

        feeds = self.store.get().feeds
        if not feeds:
            return {"ok": True, "items": [], "updated_at": now}

        async def _fetch_one(client: httpx.AsyncClient, name: str, url: str) -> list[dict[str, str]]:
            try:
                resp = await client.get(url, follow_redirects=True)
                resp.raise_for_status()
                return _parse_feed_xml(resp.text, name, max_items=5)
            except Exception:
                return []

        results: list[dict[str, str]] = []
        try:
            async with httpx.AsyncClient(
                timeout=6.0,
                headers={"User-Agent": "rasp-display/0.1 (+https://local)"},
            ) as client:
                batches = await asyncio.gather(
                    *[_fetch_one(client, f.name, f.url) for f in feeds]
                )
            # Interleave items across feeds for variety
            max_len = max((len(b) for b in batches), default=0)
            for idx in range(max_len):
                for batch in batches:
                    if idx < len(batch):
                        results.append(batch[idx])
        except Exception:
            results = []

        if results:
            self._cache = results
            self._cached_at = now
            return {"ok": True, "items": results, "updated_at": now}

        if self._cache:
            return {"ok": True, "stale": True, "items": self._cache, "updated_at": self._cached_at}

        return {
            "ok": False,
            "items": [
                {
                    "source": "rasp-display",
                    "title": "Feeds offline — connect Pi to Wi-Fi or edit config.json",
                    "link": "",
                    "published": "",
                }
            ],
            "updated_at": now,
        }
