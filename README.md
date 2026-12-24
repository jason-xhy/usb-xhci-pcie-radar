# USB / xHCI / PCIe Daily Radar

Automated daily technical intelligence pipeline tracking:
- **Upstream Linux Kernel Patches & Trees**: `lore.kernel.org/linux-usb`, `lore.kernel.org/linux-pci`, `gregkh/usb.git`, `mnyman/xhci.git`, `pci/pci.git`
- **Specification Organizations**: USB-IF (`usb.org`), PCI-SIG (`pcisig.com`), Intel xHCI Specification & errata
- **Industry & Ecosystem Developments**: USB4/TB5, PCIe 6.0/7.0/8.0, CXL over PCIe, host controllers, switches, retimers, firmware/QEMU/OS support

Public web dashboard: **https://jason-xhy.github.io/usb-xhci-pcie-radar/**

## Directory Layout

```text
usb-xhci-pcie-radar/
├── scripts/
│   ├── fetch_sources.py      # Deterministic zero-dependency collector (Atom/RSS/HTML)
│   └── build_site.py         # Static site + manifest + RSS 2.0 generator -> docs/
├── data/
│   ├── raw/YYYY-MM-DD.json   # Raw fetched upstream items & source telemetry
│   └── issues/YYYY-MM-DD.json# Analyzed daily issue JSON (canonical source of truth)
└── docs/                     # GitHub Pages root (index.html, feed.xml, data/)
```

## Daily Issue JSON Schema (`data/issues/YYYY-MM-DD.json`)

```json
{
  "date": "2026-12-24",
  "generated_at": "2026-12-24T14:30:00+08:00",
  "window": "过去 24-72 小时上游补丁与规范动态",
  "headline": "简明扼要的中文主标题",
  "executive_summary": "2-4 句高密度技术综述",
  "stats": {
    "raw_items_scanned": 120,
    "usb_patches": 5,
    "xhci_patches": 4,
    "pcie_patches": 6,
    "spec_updates": 3,
    "ecosystem_items": 4
  },
  "key_takeaways": [
    {
      "domain": "xHCI",
      "impact": "HIGH",
      "title": "要点标题",
      "summary": "深度技术研判"
    }
  ],
  "upstream_patches": [
    {
      "domain": "xHCI",
      "status": "Fix / Regression",
      "impact": "HIGH",
      "subsystem": "drivers/usb/host/xhci",
      "title": "Original English patch or commit subject",
      "author": "Author Name",
      "date": "2026-12-23",
      "source": "lore/linux-usb",
      "url": "https://lore.kernel.org/...",
      "analysis": "中文深度技术解读：根因、改动机理、受影响硬件与潜在风险。"
    }
  ],
  "spec_updates": [
    {
      "org": "USB-IF",
      "domain": "USB",
      "baseline": "USB4 v2.0 (80/120Gbps) / USB Type-C 2.4 / USB PD 3.2",
      "status": "Active Update",
      "date": "2026-12",
      "title": "规范或 ECN 动态标题",
      "url": "https://www.usb.org/...",
      "analysis": "中文解读：核心规范变化、合规认证要求及对驱动/芯片的影响。"
    }
  ],
  "ecosystem_news": [
    {
      "domain": "PCIe",
      "category": "Silicon / Platform",
      "date": "2026-12-23",
      "source": "Source Name",
      "title": "新闻标题",
      "url": "https://...",
      "analysis": "中文工程视角解读。"
    }
  ],
  "watchlist": [
    {
      "domain": "PCIe",
      "priority": "HIGH",
      "topic": "持续跟踪项标题",
      "detail": "后续需要关注的上游讨论、合入窗口或规范时间点。"
    }
  ],
  "source_telemetry": [
    {
      "name": "lore/linux-usb",
      "status": "ok",
      "count": 40,
      "url": "https://lore.kernel.org/linux-usb/"
    }
  ]
}
```

Valid `domain` values: `"USB"`, `"xHCI"`, `"PCIe"`, `"Specs"`.
Valid `impact` / `priority` values: `"HIGH"`, `"MEDIUM"`, `"LOW"`.

## Local Usage

```bash
python3 scripts/fetch_sources.py
# Analyze data/raw/YYYY-MM-DD.json and write data/issues/YYYY-MM-DD.json
python3 scripts/build_site.py
```
