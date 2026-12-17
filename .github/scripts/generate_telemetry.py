#!/usr/bin/env python3
"""Generate unified, mobile-first Void Studio GitHub Profile SVG with live telemetry."""

from __future__ import annotations

import html
import json
import os
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

USERNAME = os.environ.get("GITHUB_USERNAME", "Karthikjr48")
OUT_PATH = Path(__file__).resolve().parents[2] / "assets" / "studio-master.svg"

LANG_COLORS = {
    "JavaScript": "#f1e05a",
    "TypeScript": "#38bdf8",
    "Python": "#60a5fa",
    "PHP": "#818cf8",
    "CSS": "#c8a96e",
    "HTML": "#f97316",
    "Shell": "#10b981",
}
FALLBACK_COLOR = "#94a3b8"

HEATMAP_LEVELS = {
    0: "#0f172a",
    1: "#164e63",
    2: "#0284c7",
    3: "#38bdf8",
    4: "#7dd3fc",
}


def http_get_text(url: str, headers: dict[str, str]) -> str:
    """Fetch UTF-8 response body from URL."""
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.read().decode("utf-8", errors="replace")


def github_api(url: str, token: str | None) -> Any:
    """Call GitHub REST API cleanly."""
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{USERNAME}-studio-telemetry",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return json.loads(http_get_text(url, headers))


def fetch_contributions() -> dict[str, Any]:
    """Parse real daily contribution cells and 14-week weekly trend."""
    try:
        raw = http_get_text(
            f"https://github.com/users/{USERNAME}/contributions",
            {"User-Agent": f"{USERNAME}-studio-telemetry"},
        )
        cells = re.findall(r'data-date="([^"]+)"[^>]*data-level="([0-4])"', raw)
        cells_sorted = sorted(cells, key=lambda item: item[0])
        total_match = re.search(r"([0-9,]+)\s+contributions\s+in\s+the\s+last\s+year", raw)
        total_year = total_match.group(1) if total_match else str(len([c for c in cells_sorted if c[1] != "0"]))
        recent = cells_sorted[-98:]
        weekly_scores: list[int] = []
        for w in range(0, len(recent), 7):
            chunk = recent[w : w + 7]
            weekly_scores.append(sum(int(lvl) for _, lvl in chunk))
        return {"total_year": total_year, "cells": recent, "weekly_scores": weekly_scores}
    except Exception:
        return {"total_year": "N/A", "cells": [], "weekly_scores": []}


def fetch_languages_and_push() -> dict[str, Any]:
    """Compute language byte ratios across non-fork public repositories."""
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    repos = github_api(f"https://api.github.com/users/{USERNAME}/repos?sort=pushed&per_page=100", token)
    non_fork = [r for r in repos if not r.get("fork")]

    lang_bytes: dict[str, int] = {}
    for repo in non_fork:
        langs_url = repo.get("languages_url")
        if not langs_url:
            continue
        for lang, size in github_api(langs_url, token).items():
            lang_bytes[lang] = lang_bytes.get(lang, 0) + int(size)

    total_bytes = sum(lang_bytes.values()) or 1
    ranked = sorted(lang_bytes.items(), key=lambda x: x[1], reverse=True)
    top_langs = [
        {
            "name": name,
            "pct": (size / total_bytes) * 100.0,
            "color": LANG_COLORS.get(name, FALLBACK_COLOR),
        }
        for name, size in ranked[:5]
    ]

    latest_repo = non_fork[0]["name"] if non_fork else USERNAME
    latest_push = non_fork[0].get("pushed_at", "")[:10] if non_fork else "N/A"
    return {
        "top_langs": top_langs,
        "latest_repo": latest_repo,
        "latest_push": latest_push,
        "repo_count": len(non_fork),
    }


def build_sparkline_paths(scores: list[int], x0: float, y0: float, width: float, height: float) -> tuple[str, str]:
    """Return SVG line & closed area gradient path strings for weekly scores."""
    if len(scores) < 2:
        y_mid = y0 + height
        return f"M {x0:.1f} {y_mid:.1f} L {x0 + width:.1f} {y_mid:.1f}", ""
    max_val = max(max(scores), 1)
    step = width / (len(scores) - 1)
    pts: list[tuple[float, float]] = []
    for i, val in enumerate(scores):
        px = x0 + i * step
        py = y0 + height - ((val / max_val) * (height - 4))
        pts.append((px, py))
    line_d = "M " + " L ".join(f"{px:.1f} {py:.1f}" for px, py in pts)
    area_d = f"{line_d} L {pts[-1][0]:.1f} {y0 + height:.1f} L {pts[0][0]:.1f} {y0 + height:.1f} Z"
    return line_d, area_d


def render_svg(contrib: dict[str, Any], repo_info: dict[str, Any]) -> str:
    """Build single 600x1336 Void Studio SVG with large mobile-readable typography and zero overlaps."""
    cells: list[tuple[str, int]] = [(d, int(l)) for d, l in contrib["cells"]]
    heatmap_rects: list[str] = []
    hm_x0 = 36.0
    hm_y0 = 1094.0
    step_x = 17.5
    step_y = 14.5
    rect_w = 13.6
    rect_h = 10.6

    for idx, (date_str, lvl) in enumerate(cells):
        col = idx // 7
        row = idx % 7
        cx = hm_x0 + (col * step_x)
        cy = hm_y0 + (row * step_y)
        fill = HEATMAP_LEVELS.get(lvl, HEATMAP_LEVELS[0])
        stroke = "#bae6fd" if lvl == 4 else "#1e293b"
        stroke_op = "0.75" if lvl == 4 else "0.6"
        heatmap_rects.append(
            f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{rect_w:.1f}" height="{rect_h:.1f}" rx="2.5" '
            f'fill="{fill}" stroke="{stroke}" stroke-opacity="{stroke_op}" stroke-width="0.6">'
            f'<title>{html.escape(date_str)}: level {lvl}</title></rect>'
        )

    line_d, area_d = build_sparkline_paths(contrib.get("weekly_scores", []), 312, 1170, 162, 30)

    bar_x = 312
    bar_y = 1094
    bar_w = 252
    bar_h = 8
    top_langs: list[dict[str, Any]] = repo_info["top_langs"]
    pct_sum = sum(l["pct"] for l in top_langs) or 1.0
    cursor = float(bar_x)
    bar_segments: list[str] = []
    for idx, lang in enumerate(top_langs):
        seg_w = (lang["pct"] / pct_sum) * bar_w
        if idx == len(top_langs) - 1:
            seg_w = max(0.0, (bar_x + bar_w) - cursor)
        bar_segments.append(
            f'<rect x="{cursor:.2f}" y="{bar_y}" width="{seg_w:.2f}" height="{bar_h}" fill="{lang["color"]}"/>'
        )
        cursor += seg_w

    # 2 clean columns so every language name & percentage has ample room (0 crowding)
    legend_items: list[str] = []
    for idx, lang in enumerate(top_langs):
        col = idx % 2
        row = idx // 2
        lx = 312 + (col * 130)
        ly = 1122 + (row * 16)
        legend_items.append(
            f'<circle cx="{lx + 3.5}" cy="{ly - 3.5}" r="3" fill="{lang["color"]}"/>'
            f'<text x="{lx + 11}" y="{ly}" fill="#e2e8f0" font-size="10" class="mono">{html.escape(lang["name"])}</text>'
            f'<text x="{lx + 120}" y="{ly}" fill="#94a3b8" font-size="9.5" text-anchor="end" class="mono">{lang["pct"]:.1f}%</text>'
        )

    updated_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    latest_text = f'{repo_info["latest_repo"]} ({repo_info["latest_push"]})'

    return f"""<svg width="600" height="1336" viewBox="0 0 600 1336" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Karthik Jr — Unified Web Security &amp; Full-Stack Systems Studio">
  <style>
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace; }}
    @keyframes pulseDot {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.35; }} }}
    @keyframes flowDash {{ from {{ stroke-dashoffset: 24; }} to {{ stroke-dashoffset: 0; }} }}
    .pulse {{ animation: pulseDot 2.4s ease-in-out infinite; }}
    .dash {{ stroke-dasharray: 4 4; animation: flowDash 1.8s linear infinite; }}
  </style>
  <defs>
    <radialGradient id="topAura" cx="0" cy="0" r="1" gradientUnits="userSpaceOnUse" gradientTransform="translate(210 30) scale(360 200)">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.16"/>
      <stop offset="55%" stop-color="#1d4ed8" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="#03050a" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="topRim" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#7dd3fc" stop-opacity="0"/>
      <stop offset="35%" stop-color="#7dd3fc" stop-opacity="0.85"/>
      <stop offset="65%" stop-color="#c8a96e" stop-opacity="0.7"/>
      <stop offset="100%" stop-color="#c8a96e" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="ciBar" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#10b981"/>
      <stop offset="100%" stop-color="#7dd3fc"/>
    </linearGradient>
    <linearGradient id="sparkFill" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#7dd3fc" stop-opacity="0.42"/>
      <stop offset="100%" stop-color="#7dd3fc" stop-opacity="0.0"/>
    </linearGradient>
    <pattern id="dotMatrix" width="22" height="22" patternUnits="userSpaceOnUse">
      <circle cx="1.5" cy="1.5" r="0.85" fill="#1e293b" fill-opacity="0.7"/>
    </pattern>
    <clipPath id="langClip">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="4"/>
    </clipPath>
  </defs>

  <!-- Unified Single-Frame Void Studio Monolith -->
  <rect x="1" y="1" width="598" height="1334" rx="16" fill="#03050a" stroke="#1e293b" stroke-width="1.5"/>
  <rect x="2" y="2" width="596" height="440" rx="15" fill="url(#topAura)"/>
  <rect x="2" y="2" width="596" height="215" rx="15" fill="url(#dotMatrix)" opacity="0.55"/>
  <rect x="60" y="1.2" width="480" height="2" rx="1" fill="url(#topRim)"/>

  <!-- ================= BAND 1: IDENTITY & ZERO-TRUST HEADER (y=0..198) ================= -->
  <circle cx="28" cy="24" r="3.5" fill="#10b981" class="pulse"/>
  <text x="39" y="27.5" fill="#7dd3fc" font-size="10.5" font-weight="600" letter-spacing="0.07em" class="mono">ACTIVE // WEB SECURITY &amp; FULL-STACK</text>
  <text x="576" y="27.5" fill="#94a3b8" font-size="10.5" text-anchor="end" class="mono">CHENNAI · LOYOLA CS '27</text>
  <line x1="22" y1="41" x2="578" y2="41" stroke="#1e293b" stroke-opacity="0.75"/>

  <!-- KJ Shield Monogram -->
  <g transform="translate(22, 56)">
    <rect x="0" y="0" width="46" height="46" rx="11" fill="#091122" stroke="#7dd3fc" stroke-opacity="0.5" stroke-width="1.3"/>
    <path d="M23 6 L38 12 V22 C38 31.5 31 37.5 23 40.5 C15 37.5 8 31.5 8 22 V12 Z" fill="#040812" stroke="#7dd3fc" stroke-opacity="0.35" stroke-width="1"/>
    <text x="23" y="28" fill="#f4f6fa" font-size="15.5" font-weight="700" text-anchor="middle" letter-spacing="-0.03em" class="sans">KJ</text>
  </g>

  <text x="80" y="79" fill="#f4f6fa" font-size="28" font-weight="800" letter-spacing="-0.03em" class="sans">Karthik Jr<tspan fill="#7dd3fc">.</tspan></text>
  <text x="80" y="100" fill="#7dd3fc" font-size="12.5" font-weight="600" class="sans">Web Security &amp; Full-Stack Developer</text>
  <text x="22" y="123" fill="#cbd5e1" font-size="12" class="sans">AppSec hardening, PayPal payment forensics &amp;</text>
  <text x="22" y="139" fill="#cbd5e1" font-size="12" class="sans">zero-egress autonomous security agents.</text>

  <!-- Right Kinetic Security Loop Box (bounded strictly x=392..578) -->
  <rect x="392" y="54" width="186" height="84" rx="10" fill="#070c16" stroke="#1e293b" stroke-width="1.2"/>
  <text x="404" y="71" fill="#94a3b8" font-size="9.5" letter-spacing="0.05em" class="mono">RUNTIME BOUNDARY</text>
  <rect x="520" y="60" width="48" height="15" rx="4" fill="#06281e" stroke="#10b981" stroke-opacity="0.45"/>
  <text x="544" y="70.5" fill="#34d399" font-size="8.5" font-weight="700" text-anchor="middle" class="mono">VERIFIED</text>

  <rect x="402" y="83" width="48" height="24" rx="5" fill="#0b1324" stroke="#334155"/>
  <text x="426" y="98.5" fill="#f4f6fa" font-size="9" font-weight="600" text-anchor="middle" class="mono">INGEST</text>
  <line x1="450" y1="95" x2="461" y2="95" stroke="#7dd3fc" stroke-width="1.5" class="dash"/>
  <rect x="461" y="83" width="48" height="24" rx="5" fill="#0c1528" stroke="#7dd3fc" stroke-opacity="0.6"/>
  <text x="485" y="98.5" fill="#7dd3fc" font-size="9" font-weight="700" text-anchor="middle" class="mono">AUDIT</text>
  <line x1="509" y1="95" x2="520" y2="95" stroke="#c8a96e" stroke-width="1.5" class="dash"/>
  <rect x="520" y="83" width="48" height="24" rx="5" fill="#0b1324" stroke="#c8a96e" stroke-opacity="0.5"/>
  <text x="544" y="98.5" fill="#c8a96e" font-size="9" font-weight="600" text-anchor="middle" class="mono">ENFORCE</text>
  <text x="404" y="126" fill="#94a3b8" font-size="9.5" class="mono">Zero-Egress · CSP · HMAC · KVS</text>

  <!-- 5 Clean Hero Tags across 556px (x=22..578) -->
  <g transform="translate(22, 152)">
    <rect x="0" y="0" width="104" height="26" rx="6" fill="#090f1c" stroke="#1e293b"/>
    <circle cx="10" cy="13" r="2.5" fill="#10b981"/><text x="19" y="16.5" fill="#e2e8f0" font-size="9.5" class="mono">CSP / RFC9116</text>
    <rect x="111" y="0" width="114" height="26" rx="6" fill="#090f1c" stroke="#1e293b"/>
    <circle cx="121" cy="13" r="2.5" fill="#7dd3fc"/><text x="130" y="16.5" fill="#e2e8f0" font-size="9.5" class="mono">PAYPAL ORDERS</text>
    <rect x="232" y="0" width="114" height="26" rx="6" fill="#090f1c" stroke="#1e293b"/>
    <circle cx="242" cy="13" r="2.5" fill="#c8a96e"/><text x="251" y="16.5" fill="#e2e8f0" font-size="9.5" class="mono">FORGE / ROVO</text>
    <rect x="353" y="0" width="104" height="26" rx="6" fill="#090f1c" stroke="#1e293b"/>
    <circle cx="363" cy="13" r="2.5" fill="#38bdf8"/><text x="372" y="16.5" fill="#e2e8f0" font-size="9.5" class="mono">CF WORKERS 5M</text>
    <rect x="464" y="0" width="92" height="26" rx="6" fill="#091322" stroke="#7dd3fc" stroke-opacity="0.45"/>
    <text x="510" y="16.5" fill="#7dd3fc" font-size="9.5" font-weight="600" text-anchor="middle" class="mono">HACKERONE</text>
  </g>

  <line x1="22" y1="194" x2="578" y2="194" stroke="#1e293b"/>

  <!-- ================= BAND 2: 4 FULL-WIDTH MODULAR SYSTEMS CARDS (y=206..782) ================= -->
  <!-- 01 Transaction-Autopilot -->
  <rect x="22" y="206" width="556" height="142" rx="11" fill="#070c16" stroke="#1e293b" stroke-width="1.2"/>
  <text x="36" y="227" fill="#7dd3fc" font-size="10.5" font-weight="600" letter-spacing="0.06em" class="mono">01 // FINTECH &amp; PAYMENT FORENSICS</text>
  <text x="564" y="227" fill="#94a3b8" font-size="10" text-anchor="end" class="mono">PAYPAL AI HACKATHON · RENDER + CF</text>
  <line x1="36" y1="237" x2="564" y2="237" stroke="#162032"/>

  <text x="36" y="264" fill="#f4f6fa" font-size="21" font-weight="700" letter-spacing="-0.02em" class="sans">Transaction-Autopilot</text>
  <text x="36" y="286" fill="#cbd5e1" font-size="12" class="sans">PayPal Orders v2 &amp; Customer Disputes API v1</text>
  <text x="36" y="303" fill="#cbd5e1" font-size="12" class="sans">rebuttals via Groq LPU (&lt;1.2s), HMAC &amp; Resend.</text>
  <text x="36" y="332" fill="#94a3b8" font-size="10" class="mono">React 19 · TypeScript · Express · Dual-Port</text>

  <rect x="374" y="246" width="190" height="92" rx="8" fill="#04070e" stroke="#1e293b"/>
  <text x="387" y="264" fill="#94a3b8" font-size="9.5" letter-spacing="0.05em" class="mono">CI VERIFICATION SUITE</text>
  <text x="387" y="294" fill="#f4f6fa" font-size="27" font-weight="800" class="sans">145<tspan fill="#10b981" font-size="14" font-weight="600"> / 145</tspan></text>
  <text x="469" y="311" fill="#7dd3fc" font-size="8.4" text-anchor="middle" class="mono">41 Sec · 22 OAuth · 61 Role · 21 PII</text>
  <rect x="387" y="320" width="164" height="5" rx="2.5" fill="#1e293b"/>
  <rect x="387" y="320" width="164" height="5" rx="2.5" fill="url(#ciBar)"/>

  <!-- 02 AegisFlow SOC War Room -->
  <rect x="22" y="358" width="556" height="142" rx="11" fill="#070c16" stroke="#1e293b" stroke-width="1.2"/>
  <text x="36" y="379" fill="#c8a96e" font-size="10.5" font-weight="600" letter-spacing="0.06em" class="mono">02 // CODEGEIST 2026 SUBMISSION</text>
  <text x="564" y="379" fill="#10b981" font-size="10" font-weight="600" text-anchor="end" class="mono">RUNS ON ATLASSIAN · ZERO EGRESS</text>
  <line x1="36" y1="389" x2="564" y2="389" stroke="#162032"/>

  <text x="36" y="416" fill="#f4f6fa" font-size="21" font-weight="700" letter-spacing="-0.02em" class="sans">AegisFlow SOC War Room</text>
  <text x="36" y="438" fill="#cbd5e1" font-size="12" class="sans">Zero-egress Jira triage via @forge/llm (Claude),</text>
  <text x="36" y="455" fill="#cbd5e1" font-size="12" class="sans">Residual Blast Radius, Confluence v2 &amp; Rovo MCP.</text>
  <text x="36" y="484" fill="#94a3b8" font-size="10" class="mono">Atlassian Forge · Node 22 · UI Kit 2 · NIST SP 800-61</text>

  <rect x="380" y="398" width="184" height="92" rx="8" fill="#04070e" stroke="#1e293b"/>
  <circle cx="420" cy="442" r="23" stroke="#1e293b" stroke-width="4.5" fill="none"/>
  <circle cx="420" cy="442" r="23" stroke="#c8a96e" stroke-width="4.5" stroke-dasharray="134 145" stroke-linecap="round" transform="rotate(-90 420 442)" fill="none"/>
  <text x="420" y="447" fill="#f4f6fa" font-size="15.5" font-weight="800" text-anchor="middle" class="sans">94</text>
  <text x="420" y="479" fill="#c8a96e" font-size="8.5" font-weight="600" text-anchor="middle" class="mono">BLAST SCORE</text>
  <text x="458" y="421" fill="#10b981" font-size="10" font-weight="700" class="mono">0 OUTBOUND</text>
  <text x="458" y="439" fill="#e2e8f0" font-size="10.5" class="sans">Claude + Failover</text>
  <text x="458" y="456" fill="#94a3b8" font-size="10" class="mono">6 Rovo MCP Tools</text>
  <text x="458" y="473" fill="#7dd3fc" font-size="10" class="mono">MITRE TA0006</text>

  <!-- 03 Loyola AI Assistant (Full-Width for zero mobile squeeze!) -->
  <rect x="22" y="510" width="556" height="120" rx="11" fill="#070c16" stroke="#1e293b" stroke-width="1.2"/>
  <text x="36" y="531" fill="#10b981" font-size="10.5" font-weight="600" letter-spacing="0.06em" class="mono">03 // EDGE AI · PRODUCTION</text>
  <text x="564" y="531" fill="#7dd3fc" font-size="10" text-anchor="end" class="mono">CLOUDFLARE PAGES · &lt;400ms</text>
  <line x1="36" y1="540" x2="564" y2="540" stroke="#162032"/>

  <text x="36" y="566" fill="#f4f6fa" font-size="19.5" font-weight="700" letter-spacing="-0.02em" class="sans">Loyola AI Assistant</text>
  <text x="36" y="588" fill="#cbd5e1" font-size="12" class="sans">Dual-LLM campus &amp; LSS scholarship RAG</text>
  <text x="36" y="605" fill="#cbd5e1" font-size="12" class="sans">portal with Offline JSON KB &amp; IndexedDB.</text>

  <!-- Right routing pipeline strip inside 03 -->
  <g transform="translate(352, 558)">
    <rect x="0" y="0" width="66" height="32" rx="6" fill="#04070e" stroke="#334155"/>
    <text x="33" y="19.5" fill="#f4f6fa" font-size="9.5" font-weight="600" text-anchor="middle" class="mono">Groq 3.1</text>
    <line x1="66" y1="16" x2="77" y2="16" stroke="#7dd3fc" stroke-width="1.5" class="dash"/>
    <rect x="77" y="0" width="60" height="32" rx="6" fill="#04070e" stroke="#7dd3fc" stroke-opacity="0.5"/>
    <text x="107" y="19.5" fill="#7dd3fc" font-size="9.5" font-weight="600" text-anchor="middle" class="mono">Gemini</text>
    <line x1="137" y1="16" x2="148" y2="16" stroke="#10b981" stroke-width="1.5" class="dash"/>
    <rect x="148" y="0" width="64" height="32" rx="6" fill="#04070e" stroke="#10b981" stroke-opacity="0.5"/>
    <text x="180" y="19.5" fill="#34d399" font-size="9.5" font-weight="600" text-anchor="middle" class="mono">JSON KB</text>
    <text x="106" y="50" fill="#94a3b8" font-size="9.5" text-anchor="middle" class="mono">chatbotloyola.pages.dev · MIT</text>
  </g>

  <!-- 04 AppSec Workbench, Vuln Scanner & Foodo (Full-Width Clean 3-Column Pill Grid!) -->
  <rect x="22" y="640" width="556" height="128" rx="11" fill="#070c16" stroke="#1e293b" stroke-width="1.2"/>
  <text x="36" y="661" fill="#7dd3fc" font-size="10.5" font-weight="600" letter-spacing="0.06em" class="mono">04 // APPSEC WORKBENCH &amp; FULL-STACK SYSTEMS</text>
  <text x="564" y="661" fill="#94a3b8" font-size="10" text-anchor="end" class="mono">PORTFOLIO V3 · OWASP TOP 10</text>
  <line x1="36" y1="670" x2="564" y2="670" stroke="#162032"/>

  <g transform="translate(36, 682)">
    <rect x="0" y="0" width="170" height="72" rx="8" fill="#04070e" stroke="#1e293b"/>
    <circle cx="14" cy="20" r="3.5" fill="#7dd3fc"/>
    <text x="24" y="24" fill="#f4f6fa" font-size="12.5" font-weight="700" class="sans">6-in-1 Security Lab</text>
    <text x="12" y="43" fill="#cbd5e1" font-size="10.5" class="mono">JWT · HMAC · CSP</text>
    <text x="12" y="59" fill="#94a3b8" font-size="10" class="mono">CSPRNG · RFC 9116</text>

    <rect x="179" y="0" width="170" height="72" rx="8" fill="#04070e" stroke="#1e293b"/>
    <circle cx="193" cy="20" r="3.5" fill="#10b981"/>
    <text x="203" y="24" fill="#f4f6fa" font-size="12.5" font-weight="700" class="sans">Async Vuln Scanner</text>
    <text x="191" y="43" fill="#cbd5e1" font-size="10.5" class="mono">Python 3 · FastAPI</text>
    <text x="191" y="59" fill="#94a3b8" font-size="10" class="mono">XSS · SQLi · Headers</text>

    <rect x="358" y="0" width="170" height="72" rx="8" fill="#04070e" stroke="#1e293b"/>
    <circle cx="372" cy="20" r="3.5" fill="#c8a96e"/>
    <text x="382" y="24" fill="#f4f6fa" font-size="12.5" font-weight="700" class="sans">Foodo &amp; Yalvista</text>
    <text x="370" y="43" fill="#cbd5e1" font-size="10.5" class="mono">PHP 8 MySQL PDO</text>
    <text x="370" y="59" fill="#94a3b8" font-size="10" class="mono">Razorpay · Liquid</text>
  </g>

  <!-- ================= BAND 3: SOC RADAR & CREDENTIALS (y=778..1028) ================= -->
  <!-- 05 SOC Competency Radar -->
  <rect x="22" y="778" width="272" height="250" rx="11" fill="#070c16" stroke="#1e293b" stroke-width="1.2"/>
  <text x="36" y="800" fill="#7dd3fc" font-size="10.5" font-weight="600" letter-spacing="0.06em" class="mono">05 // SOC COMPETENCY</text>

  <g transform="translate(164, 906)">
    <polygon points="0,-46 39.8,-23 39.8,23 0,46 -39.8,23 -39.8,-23" fill="none" stroke="#1e293b" stroke-width="1"/>
    <polygon points="0,-34.5 29.9,-17.3 29.9,17.3 0,34.5 -29.9,17.3 -29.9,-17.3" fill="none" stroke="#1e293b" stroke-width="0.9"/>
    <polygon points="0,-23 19.9,-11.5 19.9,11.5 0,23 -19.9,11.5 -19.9,-11.5" fill="none" stroke="#1e293b" stroke-width="0.9"/>
    <line x1="0" y1="0" x2="0" y2="-46" stroke="#1e293b"/>
    <line x1="0" y1="0" x2="39.8" y2="-23" stroke="#1e293b"/>
    <line x1="0" y1="0" x2="39.8" y2="23" stroke="#1e293b"/>
    <line x1="0" y1="0" x2="0" y2="46" stroke="#1e293b"/>
    <line x1="0" y1="0" x2="-39.8" y2="23" stroke="#1e293b"/>
    <line x1="0" y1="0" x2="-39.8" y2="-23" stroke="#1e293b"/>

    <!-- 90%, 85%, 80%, 75%, 65%, 70% -->
    <polygon points="0,-41.4 33.8,-19.6 31.8,18.4 0,34.5 -25.9,15.0 -27.9,-16.1"
             fill="#7dd3fc" fill-opacity="0.2" stroke="#7dd3fc" stroke-width="1.8" stroke-linejoin="round"/>
    <circle cx="0" cy="-41.4" r="3" fill="#c8a96e"/>
    <circle cx="33.8" cy="-19.6" r="3" fill="#7dd3fc"/>
    <circle cx="31.8" cy="18.4" r="3" fill="#7dd3fc"/>
    <circle cx="0" cy="34.5" r="3" fill="#7dd3fc"/>
    <circle cx="-25.9" cy="15.0" r="3" fill="#c8a96e"/>
    <circle cx="-27.9" cy="-16.1" r="3" fill="#7dd3fc"/>

    <text x="0" y="-56" fill="#f4f6fa" font-size="10.5" font-weight="600" text-anchor="middle" class="mono">Wireshark 90%</text>
    <text x="45" y="-21" fill="#e2e8f0" font-size="10" text-anchor="start" class="mono">Nmap 85%</text>
    <text x="45" y="28" fill="#e2e8f0" font-size="10" text-anchor="start" class="mono">Linux 80%</text>
    <text x="0" y="64" fill="#e2e8f0" font-size="10" text-anchor="middle" class="mono">SIEM 75%</text>
    <text x="-44" y="28" fill="#cbd5e1" font-size="9.5" text-anchor="end" class="mono">Metasploit 65%</text>
    <text x="-44" y="-21" fill="#e2e8f0" font-size="10" text-anchor="end" class="mono">Snort 70%</text>
  </g>
  <text x="36" y="1012" fill="#94a3b8" font-size="10" class="mono">PCAP · Splunk · Suricata · MITRE</text>

  <!-- 06 Credentials & Stack -->
  <rect x="306" y="778" width="272" height="250" rx="11" fill="#070c16" stroke="#1e293b" stroke-width="1.2"/>
  <text x="320" y="800" fill="#10b981" font-size="10.5" font-weight="600" letter-spacing="0.06em" class="mono">06 // CREDENTIALS</text>

  <line x1="327" y1="825" x2="327" y2="942" stroke="#1e293b" stroke-width="1.5"/>

  <circle cx="327" cy="825" r="4" fill="#7dd3fc"/>
  <text x="340" y="829" fill="#f4f6fa" font-size="12.5" font-weight="600" class="sans">Loyola College Chennai</text>
  <text x="340" y="844" fill="#94a3b8" font-size="10" class="mono">B.Sc. CS (24-UCS-047) · '24–'27</text>

  <circle cx="327" cy="864" r="3.5" fill="#10b981"/>
  <text x="340" y="868" fill="#f4f6fa" font-size="12.5" font-weight="600" class="sans">AWS Academy Graduate</text>
  <text x="340" y="883" fill="#94a3b8" font-size="10" class="mono">Cloud Foundations · IAM / VPC '24</text>

  <circle cx="327" cy="903" r="3.5" fill="#38bdf8"/>
  <text x="340" y="907" fill="#f4f6fa" font-size="12.5" font-weight="600" class="sans">Deloitte Australia Cyber</text>
  <text x="340" y="922" fill="#94a3b8" font-size="10" class="mono">Forage Cyber Job Sim '24</text>

  <circle cx="327" cy="942" r="3.5" fill="#c8a96e"/>
  <text x="340" y="946" fill="#f4f6fa" font-size="12.5" font-weight="600" class="sans">HackerOne (@karthikjr)</text>
  <text x="340" y="961" fill="#94a3b8" font-size="10" class="mono">Web AppSec &amp; Bug Bounty</text>

  <line x1="320" y1="976" x2="564" y2="976" stroke="#162032"/>
  <text x="320" y="995" fill="#7dd3fc" font-size="9.5" class="mono">TS · React 19 · Python · FastAPI</text>
  <text x="320" y="1012" fill="#94a3b8" font-size="9.5" class="mono">Forge MCP · Groq · CF · Suricata</text>

  <!-- ================= BAND 4: LIVE GITHUB TELEMETRY & VELOCITY (y=1038..1268) ================= -->
  <rect x="22" y="1038" width="556" height="230" rx="11" fill="#070c16" stroke="#1e293b" stroke-width="1.2"/>
  <text x="36" y="1060" fill="#7dd3fc" font-size="10.5" font-weight="600" letter-spacing="0.06em" class="mono">07 // LIVE TELEMETRY &amp; VELOCITY</text>
  <text x="564" y="1060" fill="#f4f6fa" font-size="10.5" font-weight="600" text-anchor="end" class="mono">{html.escape(contrib['total_year'])} (1Y) · {repo_info['repo_count']} REPOS</text>
  <line x1="36" y1="1070" x2="564" y2="1070" stroke="#162032"/>

  <!-- Left: 14W Contribution Cadence Heatmap -->
  <text x="36" y="1086" fill="#94a3b8" font-size="9.5" class="mono">CONTRIBUTION CADENCE // 14W</text>
  {''.join(heatmap_rects)}

  <text x="36" y="1230" fill="#94a3b8" font-size="9.5" class="mono">LESS</text>
  <rect x="66" y="1222" width="9" height="9" rx="2" fill="{HEATMAP_LEVELS[0]}" stroke="#1e293b" stroke-width="0.6"/>
  <rect x="78" y="1222" width="9" height="9" rx="2" fill="{HEATMAP_LEVELS[1]}"/>
  <rect x="90" y="1222" width="9" height="9" rx="2" fill="{HEATMAP_LEVELS[2]}"/>
  <rect x="102" y="1222" width="9" height="9" rx="2" fill="{HEATMAP_LEVELS[3]}"/>
  <rect x="114" y="1222" width="9" height="9" rx="2" fill="{HEATMAP_LEVELS[4]}"/>
  <text x="130" y="1230" fill="#94a3b8" font-size="9.5" class="mono">MORE</text>
  <text x="278" y="1230" fill="#10b981" font-size="9.5" text-anchor="end" class="mono">AUTO-SYNC</text>

  <!-- Vertical separator inside Telemetry panel -->
  <line x1="294" y1="1078" x2="294" y2="1250" stroke="#162032"/>

  <!-- Right: Source Bytes + 14W Sparkline -->
  <text x="312" y="1086" fill="#94a3b8" font-size="9.5" class="mono">SOURCE BYTES</text>
  <text x="564" y="1086" fill="#94a3b8" font-size="9" text-anchor="end" class="mono">{html.escape(updated_utc)}</text>

  <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="4" fill="#0f172a"/>
  <g clip-path="url(#langClip)">
    {''.join(bar_segments)}
  </g>
  {''.join(legend_items)}

  <line x1="312" y1="1162" x2="564" y2="1162" stroke="#162032"/>
  <path d="{area_d}" fill="url(#sparkFill)"/>
  <path d="{line_d}" fill="none" stroke="#7dd3fc" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"/>

  <text x="564" y="1182" fill="#7dd3fc" font-size="9.5" font-weight="600" text-anchor="end" class="mono">14W ACTIVITY</text>
  <text x="564" y="1197" fill="#10b981" font-size="9" font-weight="600" text-anchor="end" class="mono">CF 5M + ACTIONS</text>

  <line x1="312" y1="1212" x2="564" y2="1212" stroke="#162032"/>
  <text x="312" y="1234" fill="#94a3b8" font-size="9.5" class="mono">LATEST PUSH</text>
  <text x="564" y="1234" fill="#f4f6fa" font-size="9.5" font-weight="600" text-anchor="end" class="mono">{html.escape(latest_text)}</text>
  <text x="36" y="1252" fill="#64748b" font-size="9" class="mono">Live GitHub API + 14W Weekly Trend Matrix</text>

  <!-- ================= BAND 5: INTEGRATED TERMINAL FOOTER (y=1278..1318) ================= -->
  <rect x="22" y="1278" width="556" height="40" rx="8" fill="#050911" stroke="#1e293b" stroke-width="1.1"/>
  <text x="36" y="1302" fill="#cbd5e1" font-size="10.5" class="mono"><tspan fill="#7dd3fc" font-weight="700">$</tspan> curl -s https://karthikjr.web.app/api/profile.json</text>
  <text x="564" y="1302" fill="#10b981" font-size="10" font-weight="600" text-anchor="end" class="mono">HTTP 200 · RFC 9116</text>
</svg>
"""


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    contrib = fetch_contributions()
    repo_info = fetch_languages_and_push()
    OUT_PATH.write_text(render_svg(contrib, repo_info), encoding="utf-8")
    print(f"Wrote {OUT_PATH}")


if __name__ == "__main__":
    main()
