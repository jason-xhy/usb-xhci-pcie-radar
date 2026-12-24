#!/usr/bin/env python3
"""Static site generator for USB / xHCI / PCIe Daily Radar.

Reads data/issues/*.json, validates schema, and generates:
- docs/index.html        (self-contained interactive SPA with embedded latest issue)
- docs/data/manifest.json
- docs/data/issues/*.json
- docs/feed.xml          (RSS 2.0)
- docs/.nojekyll
"""

from __future__ import annotations

import datetime as dt
import email.utils
import html
import json
import shutil
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
ISSUES_DIR = ROOT / "data" / "issues"
DOCS_DIR = ROOT / "docs"
DOCS_DATA_DIR = DOCS_DIR / "data"
DOCS_ISSUES_DIR = DOCS_DATA_DIR / "issues"

SITE_TITLE = "USB / xHCI / PCIe Daily Radar"
SITE_URL = "https://jason-xhy.github.io/usb-xhci-pcie-radar/"
REPO_URL = "https://github.com/jason-xhy/usb-xhci-pcie-radar"
SITE_DESC = (
    "每日追踪 Linux 上游 USB / xHCI / PCIe 社区补丁、USB-IF / PCI-SIG / xHCI 规范组织进展与硬件生态动态。"
)

REQUIRED_KEYS = {
    "date",
    "generated_at",
    "headline",
    "executive_summary",
    "key_takeaways",
    "upstream_patches",
    "spec_updates",
    "ecosystem_news",
    "watchlist",
}


def load_issues() -> list[dict[str, Any]]:
    ISSUES_DIR.mkdir(parents=True, exist_ok=True)
    issues: list[dict[str, Any]] = []
    for path in sorted(ISSUES_DIR.glob("*.json"), reverse=True):
        data = json.loads(path.read_text(encoding="utf-8"))
        missing = REQUIRED_KEYS - set(data.keys())
        if missing:
            raise ValueError(f"{path.name} missing required keys: {sorted(missing)}")
        issues.append(data)
    issues.sort(key=lambda x: x["date"], reverse=True)
    return issues


def build_rss(issues: list[dict[str, Any]]) -> str:
    now_rfc = email.utils.format_datetime(dt.datetime.now(dt.timezone.utc))
    item_xmls: list[str] = []
    for issue in issues[:30]:
        date_str = issue["date"]
        try:
            parsed = dt.datetime.fromisoformat(issue["generated_at"])
        except Exception:
            parsed = dt.datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc)
        pub_date = email.utils.format_datetime(parsed)
        link = f"{SITE_URL}#date={date_str}"
        title = f"[{date_str}] {issue['headline']}"
        highlights = " ".join(
            f"• [{t.get('domain', '')}] {t.get('title', '')}"
            for t in issue.get("key_takeaways", [])[:5]
        )
        desc = f"{issue['executive_summary']}\n\n{highlights}".strip()
        item_xmls.append(
            f"""    <item>
      <title>{html.escape(title)}</title>
      <link>{html.escape(link)}</link>
      <guid isPermaLink="false">usb-xhci-pcie-radar-{html.escape(date_str)}</guid>
      <pubDate>{pub_date}</pubDate>
      <description>{html.escape(desc)}</description>
    </item>"""
        )

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>{html.escape(SITE_TITLE)}</title>
    <link>{html.escape(SITE_URL)}</link>
    <atom:link href="{html.escape(SITE_URL)}feed.xml" rel="self" type="application/rss+xml" />
    <description>{html.escape(SITE_DESC)}</description>
    <language>zh-CN</language>
    <lastBuildDate>{now_rfc}</lastBuildDate>
{chr(10).join(item_xmls)}
  </channel>
</rss>
"""


def safe_json_for_script(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def render_html(manifest: dict[str, Any], latest_issue: dict[str, Any] | None) -> str:
    initial_payload = {
        "manifest": manifest,
        "latest_issue": latest_issue,
        "repo_url": REPO_URL,
        "site_url": SITE_URL,
    }
    initial_json = safe_json_for_script(initial_payload)

    return f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="dark">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(SITE_TITLE)} — 上游补丁与规范每日情报</title>
  <meta name="description" content="{html.escape(SITE_DESC)}" />
  <link rel="alternate" type="application/rss+xml" title="{html.escape(SITE_TITLE)} RSS" href="feed.xml" />
  <style>
    :root {{
      --bg: #090d16;
      --bg-elev: #111827;
      --bg-card: #131c2e;
      --bg-card-hover: #182338;
      --border: #1f2c44;
      --border-strong: #2d4063;
      --text: #e6edf7;
      --text-muted: #94a3b8;
      --text-dim: #64748b;
      --accent: #38bdf8;
      --accent-soft: rgba(56, 189, 248, 0.14);
      --usb: #38bdf8;
      --xhci: #a78bfa;
      --pcie: #34d399;
      --specs: #fbbf24;
      --high: #f87171;
      --high-bg: rgba(248, 113, 113, 0.14);
      --med: #fbbf24;
      --med-bg: rgba(251, 191, 36, 0.14);
      --low: #34d399;
      --low-bg: rgba(52, 211, 153, 0.14);
      --shadow: 0 12px 32px rgba(0, 0, 0, 0.35);
      --radius: 14px;
      --font-sans: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Inter", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
      --font-mono: ui-monospace, SFMono-Regular, "SF Mono", Menlo, Monaco, Consolas, monospace;
    }}
    [data-theme="light"] {{
      --bg: #f5f7fb;
      --bg-elev: #ffffff;
      --bg-card: #ffffff;
      --bg-card-hover: #f8fafc;
      --border: #e2e8f0;
      --border-strong: #cbd5e1;
      --text: #0f172a;
      --text-muted: #475569;
      --text-dim: #64748b;
      --accent: #0284c7;
      --accent-soft: rgba(2, 132, 199, 0.10);
      --usb: #0284c7;
      --xhci: #7c3aed;
      --pcie: #059669;
      --specs: #d97706;
      --high: #dc2626;
      --high-bg: rgba(220, 38, 38, 0.10);
      --med: #d97706;
      --med-bg: rgba(217, 119, 6, 0.10);
      --low: #059669;
      --low-bg: rgba(5, 150, 105, 0.10);
      --shadow: 0 8px 24px rgba(15, 23, 42, 0.06);
    }}
    * {{ box-sizing: border-box; }}
    html, body {{
      margin: 0;
      padding: 0;
      background: var(--bg);
      color: var(--text);
      font-family: var(--font-sans);
      line-height: 1.6;
      -webkit-font-smoothing: antialiased;
    }}
    a {{ color: var(--accent); text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}

    /* Top Nav */
    .topbar {{
      position: sticky;
      top: 0;
      z-index: 40;
      backdrop-filter: blur(14px);
      -webkit-backdrop-filter: blur(14px);
      background: color-mix(in srgb, var(--bg) 82%, transparent);
      border-bottom: 1px solid var(--border);
    }}
    .topbar-inner {{
      max-width: 1220px;
      margin: 0 auto;
      padding: 12px 20px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
    }}
    .brand {{
      display: flex;
      align-items: center;
      gap: 10px;
      font-weight: 700;
      letter-spacing: -0.02em;
      font-size: 16px;
      color: var(--text);
    }}
    .pulse {{
      width: 9px;
      height: 9px;
      border-radius: 50%;
      background: var(--pcie);
      box-shadow: 0 0 0 4px rgba(52, 211, 153, 0.22);
    }}
    .brand-sub {{
      font-size: 12px;
      font-weight: 500;
      color: var(--text-muted);
      border-left: 1px solid var(--border-strong);
      padding-left: 10px;
    }}
    .controls {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
    }}
    .ctrl-input, .ctrl-select, .ctrl-btn {{
      background: var(--bg-elev);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 9px;
      padding: 7px 11px;
      font-size: 13px;
      font-family: inherit;
      outline: none;
      transition: border-color 0.15s, background 0.15s;
    }}
    .ctrl-input {{ width: 210px; }}
    .ctrl-input:focus, .ctrl-select:focus {{ border-color: var(--accent); }}
    .ctrl-btn {{ cursor: pointer; display: inline-flex; align-items: center; gap: 5px; }}
    .ctrl-btn:hover {{ border-color: var(--border-strong); background: var(--bg-card-hover); text-decoration: none; }}

    /* Container */
    .container {{
      max-width: 1220px;
      margin: 0 auto;
      padding: 26px 20px 64px;
    }}

    /* Hero */
    .hero {{
      background: linear-gradient(135deg, color-mix(in srgb, var(--usb) 10%, var(--bg-card)), color-mix(in srgb, var(--xhci) 8%, var(--bg-card)) 55%, color-mix(in srgb, var(--pcie) 8%, var(--bg-card)));
      border: 1px solid var(--border);
      border-radius: 18px;
      padding: 28px;
      box-shadow: var(--shadow);
      margin-bottom: 24px;
    }}
    .hero-meta {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 10px;
      font-size: 12px;
      color: var(--text-muted);
      margin-bottom: 10px;
      font-family: var(--font-mono);
    }}
    .hero-date-pill {{
      background: var(--accent-soft);
      color: var(--accent);
      padding: 3px 10px;
      border-radius: 999px;
      font-weight: 600;
    }}
    .hero h1 {{
      margin: 0 0 12px;
      font-size: clamp(22px, 3vw, 30px);
      line-height: 1.3;
      letter-spacing: -0.02em;
    }}
    .hero p {{
      margin: 0 0 20px;
      color: var(--text-muted);
      font-size: 15px;
      max-width: 960px;
    }}

    /* KPI Strip */
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(145px, 1fr));
      gap: 12px;
    }}
    .kpi {{
      background: color-mix(in srgb, var(--bg-elev) 85%, transparent);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 12px 14px;
    }}
    .kpi-val {{
      font-size: 24px;
      font-weight: 700;
      font-family: var(--font-mono);
      line-height: 1.2;
    }}
    .kpi-label {{
      font-size: 12px;
      color: var(--text-muted);
      margin-top: 3px;
    }}

    /* Domain Filter Bar */
    .filter-bar {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 22px;
    }}
    .pills {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }}
    .pill {{
      border: 1px solid var(--border);
      background: var(--bg-elev);
      color: var(--text-muted);
      padding: 7px 14px;
      border-radius: 999px;
      font-size: 13px;
      font-weight: 500;
      cursor: pointer;
      transition: all 0.15s;
    }}
    .pill:hover {{ border-color: var(--border-strong); color: var(--text); }}
    .pill.active {{
      background: var(--accent-soft);
      border-color: var(--accent);
      color: var(--accent);
      font-weight: 600;
    }}
    .jump-links {{
      display: flex;
      flex-wrap: wrap;
      gap: 14px;
      font-size: 13px;
      color: var(--text-muted);
    }}

    /* Section */
    .section {{ margin-bottom: 34px; }}
    .section-head {{
      display: flex;
      align-items: baseline;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 14px;
      border-bottom: 1px solid var(--border);
      padding-bottom: 8px;
    }}
    .section-title {{
      font-size: 18px;
      font-weight: 700;
      margin: 0;
      display: flex;
      align-items: center;
      gap: 8px;
    }}
    .section-count {{
      font-family: var(--font-mono);
      font-size: 12px;
      color: var(--text-muted);
    }}

    /* Badges */
    .badge {{
      display: inline-flex;
      align-items: center;
      padding: 2px 8px;
      border-radius: 6px;
      font-size: 11px;
      font-weight: 600;
      font-family: var(--font-mono);
      letter-spacing: 0.02em;
      border: 1px solid transparent;
    }}
    .b-USB {{ color: var(--usb); background: color-mix(in srgb, var(--usb) 14%, transparent); border-color: color-mix(in srgb, var(--usb) 30%, transparent); }}
    .b-xHCI {{ color: var(--xhci); background: color-mix(in srgb, var(--xhci) 14%, transparent); border-color: color-mix(in srgb, var(--xhci) 30%, transparent); }}
    .b-PCIe {{ color: var(--pcie); background: color-mix(in srgb, var(--pcie) 14%, transparent); border-color: color-mix(in srgb, var(--pcie) 30%, transparent); }}
    .b-Specs {{ color: var(--specs); background: color-mix(in srgb, var(--specs) 14%, transparent); border-color: color-mix(in srgb, var(--specs) 30%, transparent); }}
    .b-HIGH {{ color: var(--high); background: var(--high-bg); }}
    .b-MEDIUM {{ color: var(--med); background: var(--med-bg); }}
    .b-LOW {{ color: var(--low); background: var(--low-bg); }}
    .b-status {{ color: var(--text-muted); background: color-mix(in srgb, var(--border) 60%, transparent); }}

    /* Grids & Cards */
    .takeaway-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
      gap: 14px;
    }}
    .card {{
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 18px;
      transition: border-color 0.15s, transform 0.15s;
    }}
    .card:hover {{ border-color: var(--border-strong); }}
    .card-top {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 7px;
      margin-bottom: 9px;
    }}
    .card-title {{
      font-size: 15px;
      font-weight: 650;
      margin: 0 0 8px;
      line-height: 1.45;
      color: var(--text);
    }}
    .card-title a {{ color: var(--text); }}
    .card-title a:hover {{ color: var(--accent); }}
    .card-body {{
      font-size: 13.5px;
      color: var(--text-muted);
      margin: 0;
    }}

    /* Patch list */
    .patch-list {{
      display: grid;
      grid-template-columns: 1fr;
      gap: 12px;
    }}
    .patch-card {{
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 16px 18px;
    }}
    .patch-card:hover {{ border-color: var(--border-strong); }}
    .patch-subsys {{
      font-family: var(--font-mono);
      font-size: 12px;
      color: var(--accent);
    }}
    .patch-subject {{
      font-family: var(--font-mono);
      font-size: 14px;
      font-weight: 600;
      margin: 6px 0 8px;
      line-height: 1.45;
      word-break: break-word;
    }}
    .patch-meta {{
      font-size: 12px;
      color: var(--text-dim);
      margin-bottom: 10px;
      display: flex;
      flex-wrap: wrap;
      gap: 14px;
    }}
    .patch-analysis {{
      font-size: 13.5px;
      color: var(--text);
      margin: 0;
      padding-top: 9px;
      border-top: 1px dashed var(--border);
    }}

    /* Spec Grid */
    .spec-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
      gap: 14px;
    }}
    .spec-baseline {{
      font-family: var(--font-mono);
      font-size: 12px;
      color: var(--specs);
      margin-bottom: 8px;
    }}

    /* Watchlist */
    .watch-list {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
      gap: 12px;
    }}

    /* Telemetry */
    .telemetry-wrap {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }}
    .tel-chip {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-family: var(--font-mono);
      font-size: 12px;
      padding: 5px 10px;
      border-radius: 8px;
      background: var(--bg-elev);
      border: 1px solid var(--border);
      color: var(--text-muted);
    }}
    .dot-ok {{ width: 7px; height: 7px; border-radius: 50%; background: var(--low); }}
    .dot-empty {{ width: 7px; height: 7px; border-radius: 50%; background: var(--med); }}
    .dot-error {{ width: 7px; height: 7px; border-radius: 50%; background: var(--high); }}

    /* Archive bar */
    .archive-list {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }}
    .archive-item {{
      font-family: var(--font-mono);
      font-size: 12px;
      padding: 6px 11px;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: var(--bg-elev);
      color: var(--text-muted);
      cursor: pointer;
    }}
    .archive-item.active {{
      border-color: var(--accent);
      color: var(--accent);
      background: var(--accent-soft);
    }}

    .empty-state {{
      padding: 28px;
      text-align: center;
      color: var(--text-dim);
      border: 1px dashed var(--border);
      border-radius: var(--radius);
      font-size: 14px;
    }}
    footer {{
      margin-top: 44px;
      padding-top: 18px;
      border-top: 1px solid var(--border);
      font-size: 12.5px;
      color: var(--text-dim);
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      gap: 10px;
    }}
    @media (max-width: 640px) {{
      .ctrl-input {{ width: 100%; }}
      .hero {{ padding: 20px; }}
      .brand-sub {{ display: none; }}
    }}
  </style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-inner">
      <div class="brand">
        <span class="pulse" aria-hidden="true"></span>
        <span>USB · xHCI · PCIe RADAR</span>
        <span class="brand-sub">上游社区补丁与规范每日情报</span>
      </div>
      <div class="controls">
        <select id="issueSelect" class="ctrl-select" aria-label="选择期数"></select>
        <input id="searchInput" class="ctrl-input" type="search" placeholder="搜索补丁 / 子系统 / 作者 / 规范..." />
        <a class="ctrl-btn" href="feed.xml" target="_blank" rel="noopener">RSS</a>
        <a class="ctrl-btn" href="{html.escape(REPO_URL)}" target="_blank" rel="noopener">GitHub</a>
        <button id="themeToggle" class="ctrl-btn" type="button" title="切换深浅主题">☀️ / 🌙</button>
      </div>
    </div>
  </header>

  <main class="container">
    <section id="heroSection" class="hero"></section>

    <div class="filter-bar">
      <div class="pills" id="domainPills">
        <button class="pill active" data-domain="ALL" type="button">全部领域</button>
        <button class="pill" data-domain="USB" type="button">USB / USB4 / Type-C</button>
        <button class="pill" data-domain="xHCI" type="button">xHCI 主控</button>
        <button class="pill" data-domain="PCIe" type="button">PCIe / CXL</button>
        <button class="pill" data-domain="Specs" type="button">规范组织</button>
      </div>
      <nav class="jump-links" aria-label="页面导航">
        <a href="#sec-takeaways">核心研判</a>
        <a href="#sec-patches">上游补丁</a>
        <a href="#sec-specs">规范组织</a>
        <a href="#sec-ecosystem">行业生态</a>
        <a href="#sec-watchlist">关注清单</a>
        <a href="#sec-archive">往期归档</a>
      </nav>
    </div>

    <section class="section" id="sec-takeaways">
      <div class="section-head">
        <h2 class="section-title">核心研判与焦点</h2>
        <span class="section-count" id="takeawayCount"></span>
      </div>
      <div class="takeaway-grid" id="takeawaysGrid"></div>
    </section>

    <section class="section" id="sec-patches">
      <div class="section-head">
        <h2 class="section-title">上游社区补丁追踪（Linux Kernel / lore / git）</h2>
        <span class="section-count" id="patchCount"></span>
      </div>
      <div class="patch-list" id="patchesList"></div>
    </section>

    <section class="section" id="sec-specs">
      <div class="section-head">
        <h2 class="section-title">规范组织最新进展（USB-IF / PCI-SIG / xHCI）</h2>
        <span class="section-count" id="specCount"></span>
      </div>
      <div class="spec-grid" id="specsGrid"></div>
    </section>

    <section class="section" id="sec-ecosystem">
      <div class="section-head">
        <h2 class="section-title">行业与硬件生态资讯</h2>
        <span class="section-count" id="ecoCount"></span>
      </div>
      <div class="takeaway-grid" id="ecoGrid"></div>
    </section>

    <section class="section" id="sec-watchlist">
      <div class="section-head">
        <h2 class="section-title">工程师持续关注清单</h2>
        <span class="section-count" id="watchCount"></span>
      </div>
      <div class="watch-list" id="watchList"></div>
    </section>

    <section class="section" id="sec-telemetry">
      <div class="section-head">
        <h2 class="section-title">本期上游数据源遥测</h2>
        <span class="section-count" id="telemetryCount"></span>
      </div>
      <div class="telemetry-wrap" id="telemetryWrap"></div>
    </section>

    <section class="section" id="sec-archive">
      <div class="section-head">
        <h2 class="section-title">每日历史归档</h2>
        <span class="section-count" id="archiveCount"></span>
      </div>
      <div class="archive-list" id="archiveList"></div>
    </section>

    <footer>
      <div>USB · xHCI · PCIe Daily Radar · 每日 09:00 (Asia/Shanghai) 自动抓取分析并更新</div>
      <div>数据源：lore.kernel.org · git.kernel.org · USB-IF · PCI-SIG · Phoronix · LWN</div>
    </footer>
  </main>

  <script>
    window.__INITIAL_DATA__ = {initial_json};
  </script>
  <script>
    (function () {{
      const INIT = window.__INITIAL_DATA__;
      const state = {{
        manifest: INIT.manifest || {{ issues: [] }},
        currentIssue: INIT.latest_issue || null,
        cache: {{}},
        domain: "ALL",
        query: "",
      }};
      if (state.currentIssue) {{
        state.cache[state.currentIssue.date] = state.currentIssue;
      }}

      // Theme persistence
      const savedTheme = localStorage.getItem("radar-theme");
      if (savedTheme === "light" || savedTheme === "dark") {{
        document.documentElement.setAttribute("data-theme", savedTheme);
      }}
      document.getElementById("themeToggle").addEventListener("click", () => {{
        const cur = document.documentElement.getAttribute("data-theme") || "dark";
        const next = cur === "dark" ? "light" : "dark";
        document.documentElement.setAttribute("data-theme", next);
        localStorage.setItem("radar-theme", next);
      }});

      function esc(str) {{
        return String(str ?? "")
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/"/g, "&quot;");
      }}

      function domainMatch(itemDomain) {{
        if (state.domain === "ALL") return true;
        return String(itemDomain || "").toLowerCase() === state.domain.toLowerCase();
      }}

      function queryMatch(...fields) {{
        if (!state.query) return true;
        const q = state.query.toLowerCase();
        return fields.some((f) => String(f || "").toLowerCase().includes(q));
      }}

      function badgeDomain(d) {{
        const safe = esc(d || "USB");
        return `<span class="badge b-${{safe}}">${{safe}}</span>`;
      }}

      function badgeImpact(lvl) {{
        const norm = (lvl || "MEDIUM").toUpperCase();
        return `<span class="badge b-${{esc(norm)}}">${{esc(norm)}}</span>`;
      }}

      function renderSelectAndArchive() {{
        const sel = document.getElementById("issueSelect");
        const arch = document.getElementById("archiveList");
        const items = state.manifest.issues || [];
        document.getElementById("archiveCount").textContent = `${{items.length}} 期`;
        sel.innerHTML = items
          .map(
            (it) =>
              `<option value="${{esc(it.date)}}" ${{
                state.currentIssue && it.date === state.currentIssue.date ? "selected" : ""
              }}>${{esc(it.date)}} · ${{esc((it.headline || "").slice(0, 26))}}</option>`
          )
          .join("");
        arch.innerHTML = items
          .map(
            (it) =>
              `<button type="button" class="archive-item ${{
                state.currentIssue && it.date === state.currentIssue.date ? "active" : ""
              }}" data-date="${{esc(it.date)}}">${{esc(it.date)}}</button>`
          )
          .join("");
        arch.querySelectorAll(".archive-item").forEach((btn) => {{
          btn.addEventListener("click", () => loadIssue(btn.dataset.date));
        }});
      }}

      function render() {{
        const issue = state.currentIssue;
        if (!issue) {{
          document.getElementById("heroSection").innerHTML =
            `<div class="empty-state">暂无日报数据，请先运行采集与分析任务。</div>`;
          return;
        }}

        const stats = issue.stats || {{}};
        const patchesAll = issue.upstream_patches || [];
        const usbCnt = stats.usb_patches ?? patchesAll.filter((p) => p.domain === "USB").length;
        const xhciCnt = stats.xhci_patches ?? patchesAll.filter((p) => p.domain === "xHCI").length;
        const pcieCnt = stats.pcie_patches ?? patchesAll.filter((p) => p.domain === "PCIe").length;
        const specCnt = stats.spec_updates ?? (issue.spec_updates || []).length;
        const rawCnt = stats.raw_items_scanned ?? 0;

        document.getElementById("heroSection").innerHTML = `
          <div class="hero-meta">
            <span class="hero-date-pill">ISSUE ${{esc(issue.date)}}</span>
            <span>覆盖窗口：${{esc(issue.window || "过去 24-72 小时")}}</span>
            <span>更新时间：${{esc(issue.generated_at)}}</span>
          </div>
          <h1>${{esc(issue.headline)}}</h1>
          <p>${{esc(issue.executive_summary)}}</p>
          <div class="kpi-grid">
            <div class="kpi"><div class="kpi-val">${{esc(rawCnt)}}</div><div class="kpi-label">上游原始信号扫描</div></div>
            <div class="kpi"><div class="kpi-val" style="color:var(--usb)">${{esc(usbCnt)}}</div><div class="kpi-label">USB / USB4 / Type-C 精选</div></div>
            <div class="kpi"><div class="kpi-val" style="color:var(--xhci)">${{esc(xhciCnt)}}</div><div class="kpi-label">xHCI 主控精选</div></div>
            <div class="kpi"><div class="kpi-val" style="color:var(--pcie)">${{esc(pcieCnt)}}</div><div class="kpi-label">PCIe / CXL 精选</div></div>
            <div class="kpi"><div class="kpi-val" style="color:var(--specs)">${{esc(specCnt)}}</div><div class="kpi-label">规范组织跟踪</div></div>
          </div>
        `;

        // 1. Key Takeaways
        const takeaways = (issue.key_takeaways || []).filter(
          (t) => domainMatch(t.domain) && queryMatch(t.title, t.summary, t.domain)
        );
        document.getElementById("takeawayCount").textContent = `${{takeaways.length}} 条`;
        document.getElementById("takeawaysGrid").innerHTML = takeaways.length
          ? takeaways
              .map(
                (t) => `
              <article class="card">
                <div class="card-top">
                  ${{badgeDomain(t.domain)}}
                  ${{badgeImpact(t.impact)}}
                </div>
                <h3 class="card-title">${{esc(t.title)}}</h3>
                <p class="card-body">${{esc(t.summary)}}</p>
              </article>`
              )
              .join("")
          : `<div class="empty-state">当前筛选条件下无核心研判条目。</div>`;

        // 2. Upstream Patches
        const patches = patchesAll.filter(
          (p) =>
            domainMatch(p.domain) &&
            queryMatch(p.title, p.subsystem, p.author, p.analysis, p.status, p.source)
        );
        document.getElementById("patchCount").textContent = `${{patches.length}} / ${{patchesAll.length}} 条`;
        document.getElementById("patchesList").innerHTML = patches.length
          ? patches
              .map(
                (p) => `
              <article class="patch-card">
                <div class="card-top">
                  ${{badgeDomain(p.domain)}}
                  ${{badgeImpact(p.impact)}}
                  <span class="badge b-status">${{esc(p.status || "Patch")}}</span>
                  <span class="patch-subsys">${{esc(p.subsystem || "")}}</span>
                </div>
                <div class="patch-subject">
                  <a href="${{esc(p.url)}}" target="_blank" rel="noopener">${{esc(p.title)}}</a>
                </div>
                <div class="patch-meta">
                  <span>作者：${{esc(p.author || "Upstream")}}</span>
                  <span>来源：${{esc(p.source || "")}}</span>
                  <span>日期：${{esc(p.date || issue.date)}}</span>
                  <a href="${{esc(p.url)}}" target="_blank" rel="noopener">查看上游原文 ↗</a>
                </div>
                <p class="patch-analysis">${{esc(p.analysis)}}</p>
              </article>`
              )
              .join("")
          : `<div class="empty-state">当前筛选条件下无匹配的上游补丁。</div>`;

        // 3. Spec Updates
        const specsAll = issue.spec_updates || [];
        const specs = specsAll.filter((s) => {{
          const domOk =
            state.domain === "ALL" ||
            state.domain === "Specs" ||
            domainMatch(s.domain);
          return domOk && queryMatch(s.org, s.title, s.baseline, s.analysis, s.status);
        }});
        document.getElementById("specCount").textContent = `${{specs.length}} 项`;
        document.getElementById("specsGrid").innerHTML = specs.length
          ? specs
              .map(
                (s) => `
              <article class="card">
                <div class="card-top">
                  <span class="badge b-Specs">${{esc(s.org)}}</span>
                  ${{badgeDomain(s.domain)}}
                  <span class="badge b-status">${{esc(s.status || "Tracking")}}</span>
                </div>
                <div class="spec-baseline">当前基线：${{esc(s.baseline || "-")}}</div>
                <h3 class="card-title">
                  <a href="${{esc(s.url)}}" target="_blank" rel="noopener">${{esc(s.title)}}</a>
                </h3>
                <p class="card-body">${{esc(s.analysis)}}</p>
                <div class="patch-meta" style="margin-top:10px;margin-bottom:0;">
                  <span>时间：${{esc(s.date || issue.date)}}</span>
                  <a href="${{esc(s.url)}}" target="_blank" rel="noopener">官方页面 ↗</a>
                </div>
              </article>`
              )
              .join("")
          : `<div class="empty-state">当前筛选条件下无规范组织条目。</div>`;

        // 4. Ecosystem News
        const ecoAll = issue.ecosystem_news || [];
        const eco = ecoAll.filter(
          (e) =>
            domainMatch(e.domain) &&
            queryMatch(e.title, e.source, e.category, e.analysis)
        );
        document.getElementById("ecoCount").textContent = `${{eco.length}} 条`;
        document.getElementById("ecoGrid").innerHTML = eco.length
          ? eco
              .map(
                (e) => `
              <article class="card">
                <div class="card-top">
                  ${{badgeDomain(e.domain)}}
                  <span class="badge b-status">${{esc(e.category || "Ecosystem")}}</span>
                </div>
                <h3 class="card-title">
                  <a href="${{esc(e.url)}}" target="_blank" rel="noopener">${{esc(e.title)}}</a>
                </h3>
                <p class="card-body">${{esc(e.analysis)}}</p>
                <div class="patch-meta" style="margin-top:10px;margin-bottom:0;">
                  <span>${{esc(e.source || "")}} · ${{esc(e.date || "")}}</span>
                  <a href="${{esc(e.url)}}" target="_blank" rel="noopener">原文链接 ↗</a>
                </div>
              </article>`
              )
              .join("")
          : `<div class="empty-state">当前筛选条件下无行业生态资讯。</div>`;

        // 5. Watchlist
        const watchAll = issue.watchlist || [];
        const watch = watchAll.filter(
          (w) =>
            domainMatch(w.domain) &&
            queryMatch(w.topic, w.detail, w.domain, w.priority)
        );
        document.getElementById("watchCount").textContent = `${{watch.length}} 项`;
        document.getElementById("watchList").innerHTML = watch.length
          ? watch
              .map(
                (w) => `
              <article class="card">
                <div class="card-top">
                  ${{badgeDomain(w.domain)}}
                  ${{badgeImpact(w.priority)}}
                </div>
                <h3 class="card-title">${{esc(w.topic)}}</h3>
                <p class="card-body">${{esc(w.detail)}}</p>
              </article>`
              )
              .join("")
          : `<div class="empty-state">当前筛选条件下无关注项。</div>`;

        // 6. Telemetry
        const tel = issue.source_telemetry || [];
        const okCount = tel.filter((t) => t.status === "ok").length;
        document.getElementById("telemetryCount").textContent = `${{okCount}} / ${{tel.length}} 源活跃`;
        document.getElementById("telemetryWrap").innerHTML = tel
          .map(
            (t) => `
          <a class="tel-chip" href="${{esc(t.url || "#")}}" target="_blank" rel="noopener">
            <span class="dot-${{esc(t.status || "empty")}}"></span>
            <span>${{esc(t.name)}}</span>
            <span>(${{esc(t.count ?? 0)}})</span>
          </a>`
          )
          .join("");

        renderSelectAndArchive();
      }}

      async function loadIssue(dateStr) {{
        if (!dateStr) return;
        if (state.cache[dateStr]) {{
          state.currentIssue = state.cache[dateStr];
          history.replaceState(null, "", `#date=${{dateStr}}`);
          render();
          return;
        }}
        try {{
          const resp = await fetch(`data/issues/${{encodeURIComponent(dateStr)}}.json`);
          if (!resp.ok) throw new Error(`HTTP ${{resp.status}}`);
          const data = await resp.json();
          state.cache[dateStr] = data;
          state.currentIssue = data;
          history.replaceState(null, "", `#date=${{dateStr}}`);
          render();
        }} catch (err) {{
          console.error("Failed to load issue", dateStr, err);
        }}
      }}

      // Events
      document.getElementById("domainPills").addEventListener("click", (ev) => {{
        const btn = ev.target.closest(".pill");
        if (!btn) return;
        state.domain = btn.dataset.domain;
        document.querySelectorAll(".pill").forEach((p) => p.classList.remove("active"));
        btn.classList.add("active");
        render();
      }});

      document.getElementById("searchInput").addEventListener("input", (ev) => {{
        state.query = ev.target.value.trim();
        render();
      }});

      document.getElementById("issueSelect").addEventListener("change", (ev) => {{
        loadIssue(ev.target.value);
      }});

      // Initial hash check
      const hashMatch = location.hash.match(/date=(\\d{{4}}-\\d{{2}}-\\d{{2}})/);
      if (hashMatch && (!state.currentIssue || state.currentIssue.date !== hashMatch[1])) {{
        loadIssue(hashMatch[1]);
      }} else {{
        render();
      }}
    }})();
  </script>
</body>
</html>
"""


def main() -> int:
    issues = load_issues()
    DOCS_ISSUES_DIR.mkdir(parents=True, exist_ok=True)

    # Copy individual issue JSON files into docs/data/issues/
    for existing in DOCS_ISSUES_DIR.glob("*.json"):
        existing.unlink()
    for issue in issues:
        src = ISSUES_DIR / f"{issue['date']}.json"
        shutil.copy2(src, DOCS_ISSUES_DIR / src.name)

    manifest = {
        "updated_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "count": len(issues),
        "latest_date": issues[0]["date"] if issues else None,
        "issues": [
            {
                "date": it["date"],
                "headline": it["headline"],
                "generated_at": it["generated_at"],
                "stats": it.get("stats", {}),
            }
            for it in issues
        ],
    }

    (DOCS_DATA_DIR / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (DOCS_DIR / "index.html").write_text(
        render_html(manifest, issues[0] if issues else None), encoding="utf-8"
    )
    (DOCS_DIR / "feed.xml").write_text(build_rss(issues), encoding="utf-8")
    (DOCS_DIR / ".nojekyll").write_text("", encoding="utf-8")

    print(
        f"Built static site in {DOCS_DIR} ({len(issues)} issue(s), latest={manifest['latest_date']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
