#!/usr/bin/env python3
"""Zero-dependency daily collector for USB, xHCI, and PCIe upstream patches,
merged kernel commits, specification organizations, and ecosystem news feeds.

Writes raw snapshot to data/raw/YYYY-MM-DD.json.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import html
import json
import os
import re
import ssl
import subprocess
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"

USER_AGENT = (
    "Mozilla/5.0 (compatible; USB-xHCI-PCIe-Radar/1.0; "
    "+https://jason-xhy.github.io/usb-xhci-pcie-radar/)"
)

# Strict technical keyword regex for general news feeds (Phoronix / LWN)
NEWS_KEYWORDS_RE = re.compile(
    r"\b(usb|usb4|usb3|usb2|xhci|ehci|ohci|dwc3|cdns3|type-?c|ucsi|"
    r"thunderbolt|pcie|pci-e|pci\s+express|pci\s+device|cxl|aspm|aer|"
    r"sr-?iov|pciehp|msi-x|retimer|copprlink|pci-sig|pcisig|usb-if|usbif|"
    r"nvme|iommu|tdisp)\b",
    re.IGNORECASE,
)

XHCI_RE = re.compile(r"\b(xhci|xhci-hcd|xhci_hcd|trb|erdp|erst|dcbaa|xhsett|xhcicv)\b", re.IGNORECASE)
PCIE_RE = re.compile(
    r"\b(pcie|pci-e|pci\b|cxl|aspm|aer|sriov|sr-iov|pci-sig|pcisig|copprlink|"
    r"retimer|flit|dpc|ecam|doe|tdisp|msi-x|msix|pciehp|nvme|iommu|vfio|vmd)\b",
    re.IGNORECASE,
)

ATOM_NS = {"atom": "http://www.w3.org/2005/Atom"}


def build_ssl_context() -> ssl.SSLContext:
    return ssl.create_default_context()


def get_github_token() -> str:
    env_tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if env_tok:
        return env_tok.strip()
    try:
        out = subprocess.check_output(
            ["gh", "auth", "token"], stderr=subprocess.DEVNULL, text=True, timeout=5
        ).strip()
        return out
    except Exception:
        return ""


def fetch_url(
    url: str,
    timeout: int = 20,
    extra_headers: dict[str, str] | None = None,
) -> tuple[str | None, str | None]:
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/atom+xml, application/rss+xml, application/xml, application/json, text/html;q=0.9, */*;q=0.8",
    }
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=build_ssl_context()) as resp:
            raw = resp.read()
            charset = resp.headers.get_content_charset() or "utf-8"
            return raw.decode(charset, errors="replace"), None
    except Exception as exc:  # noqa: BLE001
        return None, f"{type(exc).__name__}: {exc}"


def strip_html(text: str) -> str:
    text = re.sub(r"<script\b[^>]*>.*?</script>", " ", text, flags=re.S | re.I)
    text = re.sub(r"<style\b[^>]*>.*?</style>", " ", text, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def infer_domain(title: str, default_domain: str) -> str:
    if XHCI_RE.search(title):
        return "xHCI"
    if default_domain in ("USB", "xHCI", "PCIe", "Specs"):
        return default_domain
    if PCIE_RE.search(title):
        return "PCIe"
    return "USB"


def find_first(elem: ET.Element, paths: list[tuple[str, dict[str, str] | None]]) -> ET.Element | None:
    for path, ns in paths:
        found = elem.find(path, ns) if ns is not None else elem.find(path)
        if found is not None:
            return found
    return None


def parse_atom_or_rss(
    xml_text: str,
    source_name: str,
    default_domain: str,
    filter_keywords: bool = False,
    limit: int = 40,
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return items

    tag_lower = root.tag.lower()
    if tag_lower.endswith("feed"):
        entries = root.findall("atom:entry", ATOM_NS)
        if not entries:
            entries = root.findall("entry")
        for entry in entries:
            title_el = find_first(entry, [("atom:title", ATOM_NS), ("title", None)])
            title = (title_el.text or "").strip() if title_el is not None else ""
            if not title:
                continue

            link = ""
            links = entry.findall("atom:link", ATOM_NS) or entry.findall("link")
            for link_el in links:
                href = link_el.attrib.get("href", "")
                rel = link_el.attrib.get("rel", "alternate")
                if href and (rel == "alternate" or not link):
                    link = href

            author_el = find_first(
                entry, [("atom:author/atom:name", ATOM_NS), ("author/name", None)]
            )
            author = (author_el.text or "").strip() if author_el is not None else ""

            updated_el = find_first(
                entry,
                [
                    ("atom:updated", ATOM_NS),
                    ("atom:published", ATOM_NS),
                    ("updated", None),
                    ("published", None),
                ],
            )
            date_str = (updated_el.text or "").strip() if updated_el is not None else ""

            summary_el = find_first(
                entry,
                [
                    ("atom:summary", ATOM_NS),
                    ("atom:content", ATOM_NS),
                    ("summary", None),
                    ("content", None),
                ],
            )
            summary = strip_html("".join(summary_el.itertext()))[:650] if summary_el is not None else ""

            combined = f"{title} {summary}"
            if filter_keywords and not NEWS_KEYWORDS_RE.search(combined):
                continue

            items.append(
                {
                    "source": source_name,
                    "domain": infer_domain(title, default_domain),
                    "title": html.unescape(title),
                    "author": html.unescape(author),
                    "date": date_str,
                    "url": link,
                    "snippet": summary,
                }
            )
            if len(items) >= limit:
                break
    else:
        for entry in root.findall(".//item"):
            title = (entry.findtext("title") or "").strip()
            if not title:
                continue
            link = (entry.findtext("link") or "").strip()
            author = (
                entry.findtext("author")
                or entry.findtext("{http://purl.org/dc/elements/1.1/}creator")
                or ""
            ).strip()
            date_str = (
                entry.findtext("pubDate")
                or entry.findtext("{http://purl.org/dc/elements/1.1/}date")
                or ""
            ).strip()
            desc = strip_html(entry.findtext("description") or "")[:650]

            combined = f"{title} {desc}"
            if filter_keywords and not NEWS_KEYWORDS_RE.search(combined):
                continue

            items.append(
                {
                    "source": source_name,
                    "domain": infer_domain(title, default_domain),
                    "title": html.unescape(title),
                    "author": html.unescape(author),
                    "date": date_str,
                    "url": link,
                    "snippet": desc,
                }
            )
            if len(items) >= limit:
                break

    return items


def parse_github_commits(
    json_text: str,
    source_name: str,
    default_domain: str,
    limit: int = 12,
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    try:
        arr = json.loads(json_text)
    except json.JSONDecodeError:
        return items
    if not isinstance(arr, list):
        return items

    for c in arr[:limit]:
        commit = c.get("commit", {})
        msg = (commit.get("message") or "").strip()
        lines = [ln.strip() for ln in msg.splitlines() if ln.strip()]
        subject = lines[0] if lines else ""
        if not subject:
            continue
        author_obj = commit.get("author") or {}
        snippet = " ".join(lines[1:])[:550]
        items.append(
            {
                "source": source_name,
                "domain": infer_domain(subject, default_domain),
                "title": subject,
                "author": author_obj.get("name", ""),
                "date": author_obj.get("date", ""),
                "url": c.get("html_url", ""),
                "snippet": snippet,
            }
        )
    return items


def parse_html_links(
    html_text: str,
    base_url: str,
    source_name: str,
    default_domain: str,
    href_pattern: str,
    limit: int = 20,
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    link_re = re.compile(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', re.S | re.I)
    href_re = re.compile(href_pattern, re.I)

    for match in link_re.finditer(html_text):
        href, inner = match.groups()
        if not href_re.search(href):
            continue
        title = strip_html(inner)
        if len(title) < 12:
            continue
        if href.startswith("/"):
            url = base_url.rstrip("/") + href
        elif href.startswith("http"):
            url = href
        else:
            url = base_url.rstrip("/") + "/" + href.lstrip("/")
        if url in seen:
            continue
        seen.add(url)
        items.append(
            {
                "source": source_name,
                "domain": infer_domain(title, default_domain),
                "title": title[:220],
                "author": source_name,
                "date": "",
                "url": url,
                "snippet": "",
            }
        )
        if len(items) >= limit:
            break
    return items


SOURCES: list[dict[str, Any]] = [
    {
        "name": "lore/linux-usb",
        "kind": "feed",
        "url": "https://lore.kernel.org/linux-usb/new.atom",
        "home_url": "https://lore.kernel.org/linux-usb/",
        "domain": "USB",
        "filter_keywords": False,
        "limit": 40,
    },
    {
        "name": "lore/linux-pci",
        "kind": "feed",
        "url": "https://lore.kernel.org/linux-pci/new.atom",
        "home_url": "https://lore.kernel.org/linux-pci/",
        "domain": "PCIe",
        "filter_keywords": False,
        "limit": 40,
    },
    {
        "name": "lore/linux-cxl",
        "kind": "feed",
        "url": "https://lore.kernel.org/linux-cxl/new.atom",
        "home_url": "https://lore.kernel.org/linux-cxl/",
        "domain": "PCIe",
        "filter_keywords": False,
        "limit": 25,
    },
    {
        "name": "linux/drivers/usb/host",
        "kind": "github_commits",
        "url": "https://api.github.com/repos/torvalds/linux/commits?path=drivers/usb/host&per_page=12",
        "home_url": "https://github.com/torvalds/linux/commits/master/drivers/usb/host",
        "domain": "xHCI",
        "limit": 12,
    },
    {
        "name": "linux/drivers/usb",
        "kind": "github_commits",
        "url": "https://api.github.com/repos/torvalds/linux/commits?path=drivers/usb&per_page=12",
        "home_url": "https://github.com/torvalds/linux/commits/master/drivers/usb",
        "domain": "USB",
        "limit": 12,
    },
    {
        "name": "linux/drivers/pci",
        "kind": "github_commits",
        "url": "https://api.github.com/repos/torvalds/linux/commits?path=drivers/pci&per_page=12",
        "home_url": "https://github.com/torvalds/linux/commits/master/drivers/pci",
        "domain": "PCIe",
        "limit": 12,
    },
    {
        "name": "linux/drivers/thunderbolt",
        "kind": "github_commits",
        "url": "https://api.github.com/repos/torvalds/linux/commits?path=drivers/thunderbolt&per_page=8",
        "home_url": "https://github.com/torvalds/linux/commits/master/drivers/thunderbolt",
        "domain": "USB",
        "limit": 8,
    },
    {
        "name": "Phoronix",
        "kind": "feed",
        "url": "https://www.phoronix.com/rss.php",
        "home_url": "https://www.phoronix.com/",
        "domain": "News",
        "filter_keywords": True,
        "limit": 20,
    },
    {
        "name": "LWN.net",
        "kind": "feed",
        "url": "https://lwn.net/headlines/rss",
        "home_url": "https://lwn.net/",
        "domain": "News",
        "filter_keywords": True,
        "limit": 15,
    },
    {
        "name": "PCI-SIG Blog",
        "kind": "html",
        "url": "https://pcisig.com/blog",
        "home_url": "https://pcisig.com/blog",
        "base_url": "https://pcisig.com",
        "href_pattern": r"/blog/",
        "domain": "Specs",
        "limit": 15,
    },
    {
        "name": "USB-IF Press",
        "kind": "html",
        "url": "https://www.usb.org/press",
        "home_url": "https://www.usb.org/press",
        "base_url": "https://www.usb.org",
        "href_pattern": r"(/sites/default/files/|/press|/news)",
        "domain": "Specs",
        "limit": 15,
    },
    {
        "name": "USB-IF Documents",
        "kind": "html",
        "url": "https://www.usb.org/documents",
        "home_url": "https://www.usb.org/documents",
        "base_url": "https://www.usb.org",
        "href_pattern": r"(/document-library/|/sites/default/files/)",
        "domain": "Specs",
        "limit": 20,
    },
]


def fetch_one(src: dict[str, Any], gh_token: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    extra_headers: dict[str, str] = {}
    if src["kind"] == "github_commits":
        extra_headers["Accept"] = "application/vnd.github+json"
        if gh_token:
            extra_headers["Authorization"] = f"Bearer {gh_token}"

    text, err = fetch_url(src["url"], extra_headers=extra_headers)
    if err or not text:
        return (
            {
                "name": src["name"],
                "status": "error",
                "count": 0,
                "url": src["home_url"],
                "error": err or "empty response",
            },
            [],
        )
    if src["kind"] == "feed":
        items = parse_atom_or_rss(
            text,
            source_name=src["name"],
            default_domain=src["domain"],
            filter_keywords=src.get("filter_keywords", False),
            limit=src.get("limit", 30),
        )
    elif src["kind"] == "github_commits":
        items = parse_github_commits(
            text,
            source_name=src["name"],
            default_domain=src["domain"],
            limit=src.get("limit", 12),
        )
    else:
        items = parse_html_links(
            text,
            base_url=src["base_url"],
            source_name=src["name"],
            default_domain=src["domain"],
            href_pattern=src["href_pattern"],
            limit=src.get("limit", 15),
        )
    return (
        {
            "name": src["name"],
            "status": "ok" if items else "empty",
            "count": len(items),
            "url": src["home_url"],
        },
        items,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch daily USB/xHCI/PCIe upstream sources.")
    parser.add_argument(
        "--date",
        default=dt.datetime.now().strftime("%Y-%m-%d"),
        help="Target issue date YYYY-MM-DD (default: local today)",
    )
    args = parser.parse_args()

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    gh_token = get_github_token()
    telemetry: list[dict[str, Any]] = []
    all_items: list[dict[str, Any]] = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(fetch_one, src, gh_token) for src in SOURCES]
        for fut in futures:
            meta, items = fut.result()
            telemetry.append(meta)
            all_items.extend(items)

    seen: set[tuple[str, str, str]] = set()
    deduped: list[dict[str, Any]] = []
    for item in all_items:
        key = (item["source"], item["url"], item["title"])
        if key in seen:
            continue
        seen.add(key)
        deduped.append(item)

    payload = {
        "date": args.date,
        "fetched_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "total_items": len(deduped),
        "telemetry": telemetry,
        "items": deduped,
    }

    out_path = RAW_DIR / f"{args.date}.json"
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    ok_count = sum(1 for t in telemetry if t["status"] == "ok")
    print(f"Wrote {out_path} ({len(deduped)} items from {ok_count}/{len(telemetry)} active sources)")
    for t in telemetry:
        err_suffix = f" ({t['error']})" if t.get("error") else ""
        print(f"  - {t['name']:26s} [{t['status']:5s}] count={t['count']}{err_suffix}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
