#!/usr/bin/env python3
"""Generate unified Obsidian & Champagne Gold Bento Studio SVG with live GitHub telemetry."""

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
OUT_PATH = Path(__file__).resolve().parents[2] / "assets" / "bento-master.svg"

LANG_COLORS = {
    "JavaScript": "#f1e05a",
    "TypeScript": "#38bdf8",
    "Python": "#3572A5",
    "PHP": "#818cf8",
    "CSS": "#c8a96e",
    "HTML": "#f97316",
    "Shell": "#10b981",
}
FALLBACK_COLOR = "#a1a1aa"

HEATMAP_LEVELS = {
    0: "#16161a",
    1: "#3d3320",
    2: "#6b5732",
    3: "#9e7f47",
    4: "#c8a96e",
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
        "User-Agent": f"{USERNAME}-bento-master",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return json.loads(http_get_text(url, headers))


def fetch_contributions() -> dict[str, Any]:
    """Parse real daily contribution cells and 14-week weekly trend."""
    try:
        raw = http_get_text(
            f"https://github.com/users/{USERNAME}/contributions",
            {"User-Agent": f"{USERNAME}-bento-master"},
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
    """Build 860x1236 unified Obsidian & Champagne Gold Bento chassis SVG."""
    cells: list[tuple[str, int]] = [(d, int(l)) for d, l in contrib["cells"]]
    heatmap_rects: list[str] = []
    hm_x0 = 32.0
    hm_y0 = 1010.0
    step_x = 27.2
    step_y = 14.4
    rect_w = 19.0
    rect_h = 10.6

    for idx, (date_str, lvl) in enumerate(cells):
        col = idx // 7
        row = idx % 7
        cx = hm_x0 + (col * step_x)
        cy = hm_y0 + (row * step_y)
        fill = HEATMAP_LEVELS.get(lvl, HEATMAP_LEVELS[0])
        stroke = "#c8a96e" if lvl == 4 else "#27272a"
        stroke_op = "0.75" if lvl == 4 else "0.55"
        heatmap_rects.append(
            f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{rect_w:.1f}" height="{rect_h:.1f}" rx="2.5" '
            f'fill="{fill}" stroke="{stroke}" stroke-opacity="{stroke_op}" stroke-width="0.6">'
            f'<title>{html.escape(date_str)}: level {lvl}</title></rect>'
        )

    line_d, area_d = build_sparkline_paths(contrib.get("weekly_scores", []), 464, 1082, 178, 24)

    bar_x = 464
    bar_y = 1012
    bar_w = 362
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

    legend_items: list[str] = []
    for idx, lang in enumerate(top_langs):
        col = idx % 3
        row = idx // 3
        lx = 464 + (col * 123)
        ly = 1040 + (row * 20)
        legend_items.append(
            f'<circle cx="{lx + 4}" cy="{ly - 3.5}" r="3.2" fill="{lang["color"]}"/>'
            f'<text x="{lx + 12}" y="{ly}" fill="#e4e4e7" font-size="10.5" class="mono">{html.escape(lang["name"])}</text>'
            f'<text x="{lx + 114}" y="{ly}" fill="#a1a1aa" font-size="10" text-anchor="end" class="mono">{lang["pct"]:.1f}%</text>'
        )

    updated_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    latest_text = f'{repo_info["latest_repo"]} ({repo_info["latest_push"]})'

    return f"""<svg width="860" height="1236" viewBox="0 0 860 1236" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Karthik Jr — Unified Obsidian &amp; Gold Bento Studio">
  <style>
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace; }}
    @keyframes pulseDot {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.35; }} }}
    @keyframes flowDash {{ from {{ stroke-dashoffset: 24; }} to {{ stroke-dashoffset: 0; }} }}
    @keyframes scanSweep {{ 0% {{ transform: translateX(0px); opacity: 0; }} 30% {{ opacity: 0.85; }} 70% {{ opacity: 0.85; }} 100% {{ transform: translateX(224px); opacity: 0; }} }}
    .pulse {{ animation: pulseDot 2.4s ease-in-out infinite; }}
    .dash {{ stroke-dasharray: 4 4; animation: flowDash 1.8s linear infinite; }}
    .sweep {{ animation: scanSweep 3.8s ease-in-out infinite; }}
  </style>
  <defs>
    <radialGradient id="goldGlow" cx="0" cy="0" r="1" gradientUnits="userSpaceOnUse" gradientTransform="translate(150 40) scale(380 200)">
      <stop offset="0%" stop-color="#c8a96e" stop-opacity="0.16"/>
      <stop offset="60%" stop-color="#c8a96e" stop-opacity="0.04"/>
      <stop offset="100%" stop-color="#050507" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="radarGlow" cx="0" cy="0" r="1" gradientUnits="userSpaceOnUse" gradientTransform="translate(694 378) scale(110 110)">
      <stop offset="0%" stop-color="#c8a96e" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#09090b" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="topGoldLine" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#c8a96e" stop-opacity="0"/>
      <stop offset="50%" stop-color="#c8a96e" stop-opacity="0.95"/>
      <stop offset="100%" stop-color="#c8a96e" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="sparkGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#c8a96e" stop-opacity="0.4"/>
      <stop offset="100%" stop-color="#c8a96e" stop-opacity="0.0"/>
    </linearGradient>
    <pattern id="dotGrid" width="22" height="22" patternUnits="userSpaceOnUse">
      <circle cx="1.5" cy="1.5" r="0.85" fill="#27272a" fill-opacity="0.75"/>
    </pattern>
    <clipPath id="langClip">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="4"/>
    </clipPath>
  </defs>

  <!-- Unified Obsidian Bento Chassis (eliminates white seams on Light Mode) -->
  <rect x="0.75" y="0.75" width="858.5" height="1234.5" rx="14" fill="#050507" stroke="#27272a" stroke-width="1.5"/>

  <!-- ================= ROW 1: HERO BENTO (x=12..848, y=12..244) ================= -->
  <g>
    <rect x="12" y="12" width="836" height="232" rx="11" fill="#09090b" stroke="#27272a" stroke-width="1.2"/>
    <rect x="13" y="13" width="834" height="230" rx="10" fill="url(#dotGrid)" opacity="0.6"/>
    <rect x="13" y="13" width="834" height="230" rx="10" fill="url(#goldGlow)"/>
    <rect x="92" y="12.5" width="676" height="1.5" fill="url(#topGoldLine)"/>

    <circle cx="34" cy="36" r="3.5" fill="#10b981" class="pulse"/>
    <text x="45" y="39.5" fill="#c8a96e" font-size="10.5" font-weight="600" letter-spacing="0.1em" class="mono">ACTIVE // WEB SECURITY &amp; FULL-STACK ARCHITECTURE</text>
    <text x="826" y="39.5" fill="#a1a1aa" font-size="10.5" text-anchor="end" class="mono">CHENNAI · LOYOLA CS '27 · 13.08°N</text>
    <line x1="30" y1="53" x2="830" y2="53" stroke="#1f1f23"/>

    <!-- KJ Monogram Crest -->
    <g transform="translate(30, 72)">
      <rect x="0" y="0" width="48" height="48" rx="11" fill="#14110b" stroke="#c8a96e" stroke-opacity="0.55" stroke-width="1.3"/>
      <path d="M24 6 L39 12.5 V22.5 C39 32 32 38 24 41.5 C16 38 9 32 9 22.5 V12.5 Z" fill="#09090b" stroke="#c8a96e" stroke-opacity="0.4" stroke-width="1"/>
      <text x="24" y="29" fill="#f5f2ec" font-size="16" font-weight="700" text-anchor="middle" letter-spacing="-0.03em" class="sans">KJ</text>
    </g>

    <text x="90" y="96" fill="#f5f2ec" font-size="33" font-weight="800" letter-spacing="-0.03em" class="sans">Karthik Jr<tspan fill="#c8a96e">.</tspan></text>
    <text x="91" y="117" fill="#c8a96e" font-size="12" font-weight="600" letter-spacing="0.06em" class="mono">WEB SECURITY &amp; FULL-STACK DEVELOPER · APPSEC &amp; AI</text>
    <text x="30" y="150" fill="#d4d4d8" font-size="13.5" class="sans">AppSec hardening, PayPal payment forensics &amp; zero-egress autonomous agents.</text>

    <!-- 4 Spec Pills -->
    <g transform="translate(30, 178)">
      <rect x="0" y="0" width="122" height="28" rx="6" fill="#101014" stroke="#27272a"/>
      <circle cx="13" cy="14" r="2.6" fill="#10b981"/><text x="22" y="18" fill="#e4e4e7" font-size="10" class="mono">CSP · RFC 9116</text>

      <rect x="132" y="0" width="132" height="28" rx="6" fill="#101014" stroke="#27272a"/>
      <circle cx="145" cy="14" r="2.6" fill="#c8a96e"/><text x="154" y="18" fill="#e4e4e7" font-size="10" class="mono">PAYPAL ORDERS v2</text>

      <rect x="274" y="0" width="130" height="28" rx="6" fill="#101014" stroke="#27272a"/>
      <circle cx="287" cy="14" r="2.6" fill="#38bdf8"/><text x="296" y="18" fill="#e4e4e7" font-size="10" class="mono">FORGE / ROVO MCP</text>

      <rect x="414" y="0" width="90" height="28" rx="6" fill="#14110b" stroke="#c8a96e" stroke-opacity="0.5"/>
      <text x="459" y="18" fill="#c8a96e" font-size="10" font-weight="600" text-anchor="middle" class="mono">HACKERONE</text>
    </g>

    <!-- Right Kinetic Security Topology -->
    <rect x="536" y="66" width="294" height="156" rx="10" fill="#0d0d11" stroke="#27272a" stroke-width="1.2"/>
    <text x="552" y="87" fill="#a1a1aa" font-size="9.5" letter-spacing="0.08em" class="mono">TELEMETRY // EXECUTION TOPOLOGY</text>
    <rect x="760" y="74" width="58" height="18" rx="4" fill="#06281e" stroke="#10b981" stroke-opacity="0.45"/>
    <text x="789" y="86.5" fill="#34d399" font-size="8.5" font-weight="700" text-anchor="middle" class="mono">ZERO-TRUST</text>

    <rect x="552" y="106" width="76" height="36" rx="6" fill="#131318" stroke="#3f3f46"/>
    <text x="590" y="122" fill="#f5f2ec" font-size="9.5" font-weight="700" text-anchor="middle" class="mono">INGEST</text>
    <text x="590" y="135" fill="#a1a1aa" font-size="8" text-anchor="middle" class="mono">Jira · PayPal</text>

    <line x1="628" y1="124" x2="646" y2="124" stroke="#c8a96e" stroke-width="1.5" class="dash"/>
    <rect x="646" y="106" width="76" height="36" rx="6" fill="#15120c" stroke="#c8a96e" stroke-opacity="0.65"/>
    <text x="684" y="122" fill="#c8a96e" font-size="9.5" font-weight="700" text-anchor="middle" class="mono">VERIFY</text>
    <text x="684" y="135" fill="#d4d4d8" font-size="8" text-anchor="middle" class="mono">Groq / Claude</text>

    <line x1="722" y1="124" x2="740" y2="124" stroke="#38bdf8" stroke-width="1.5" class="dash"/>
    <rect x="740" y="106" width="76" height="36" rx="6" fill="#0d1520" stroke="#38bdf8" stroke-opacity="0.55"/>
    <text x="778" y="122" fill="#38bdf8" font-size="9.5" font-weight="700" text-anchor="middle" class="mono">ENFORCE</text>
    <text x="778" y="135" fill="#bae6fd" font-size="8" text-anchor="middle" class="mono">MCP / REST v3</text>

    <line x1="552" y1="158" x2="816" y2="158" stroke="#1f1f23"/>
    <rect x="552" y="157" width="38" height="2" rx="1" fill="#c8a96e" class="sweep"/>
    <circle cx="556" cy="179" r="3" fill="#10b981"/>
    <text x="565" y="182.5" fill="#e4e4e7" font-size="10" font-weight="600" class="mono">145/145 CI PASS</text>
    <text x="816" y="182.5" fill="#c8a96e" font-size="10" text-anchor="end" class="mono">&lt;1.2s INFERENCE</text>
    <text x="552" y="203" fill="#a1a1aa" font-size="9.5" class="mono">HMAC-SHA256 · Zero Egress · CF 5m Cron</text>
  </g>

  <!-- ================= ROW 2: TRANSACTION-AUTOPILOT (516) + SOC RADAR (308) (y=256..496) ================= -->
  <!-- 01 Transaction-Autopilot -->
  <g>
    <rect x="12" y="256" width="516" height="240" rx="11" fill="#09090b" stroke="#27272a" stroke-width="1.2"/>
    <text x="32" y="282" fill="#c8a96e" font-size="10" font-weight="600" letter-spacing="0.08em" class="mono">01 // FLAGSHIP FINTECH ENGINE</text>
    <text x="508" y="282" fill="#a1a1aa" font-size="9.5" text-anchor="end" class="mono">PAYPAL AI HACKATHON · RENDER + CF</text>

    <text x="32" y="309" fill="#f5f2ec" font-size="20" font-weight="700" letter-spacing="-0.02em" class="sans">Transaction-Autopilot</text>
    <text x="32" y="328" fill="#d4d4d8" font-size="11.5" class="sans">PayPal Orders v2 forensics, Customer Disputes API v1 rebuttal &amp; Resend.</text>

    <!-- Browser Wireframe Mockup -->
    <rect x="32" y="342" width="476" height="114" rx="8" fill="#0d0d11" stroke="#27272a"/>
    <rect x="32" y="342" width="476" height="22" rx="8" fill="#131318"/>
    <circle cx="46" cy="353" r="3" fill="#ef4444"/><circle cx="57" cy="353" r="3" fill="#c8a96e"/><circle cx="68" cy="353" r="3" fill="#10b981"/>
    <text x="82" y="356.5" fill="#d4d4d8" font-size="9" class="mono">transaction-autopilot.onrender.com</text>
    <text x="496" y="356.5" fill="#10b981" font-size="9" text-anchor="end" class="mono">● CF 5M KEEP-ALIVE</text>

    <text x="44" y="382" fill="#10b981" font-size="9.5" font-weight="700" class="mono">PASS</text><text x="78" y="382" fill="#e4e4e7" font-size="10" class="mono">Security Remediation (41/41)</text>
    <text x="44" y="399" fill="#10b981" font-size="9.5" font-weight="700" class="mono">PASS</text><text x="78" y="399" fill="#e4e4e7" font-size="10" class="mono">PayPal OAuth &amp; Scopes (22/22)</text>
    <text x="44" y="416" fill="#10b981" font-size="9.5" font-weight="700" class="mono">PASS</text><text x="78" y="416" fill="#e4e4e7" font-size="10" class="mono">Role Boundary Isolation (61/61)</text>
    <text x="44" y="433" fill="#10b981" font-size="9.5" font-weight="700" class="mono">PASS</text><text x="78" y="433" fill="#e4e4e7" font-size="10" class="mono">SMTP &amp; PII Privacy (21/21)</text>

    <line x1="312" y1="370" x2="312" y2="444" stroke="#27272a"/>
    <text x="328" y="382" fill="#a1a1aa" font-size="9" class="mono">TEST VERIFICATION</text>
    <text x="328" y="412" fill="#f5f2ec" font-size="25" font-weight="800" class="sans">145<tspan fill="#a1a1aa" font-size="13">/145</tspan></text>
    <rect x="328" y="422" width="164" height="5" rx="2.5" fill="#1f1f23"/>
    <rect x="328" y="422" width="164" height="5" rx="2.5" fill="#10b981"/>
    <text x="328" y="442" fill="#38bdf8" font-size="9" class="mono">HMAC-SHA256 · Groq LLaMA-3.3</text>

    <text x="32" y="480" fill="#a1a1aa" font-size="10" class="mono">React 19 · TypeScript · Express · Dual-Port</text>
    <text x="508" y="480" fill="#c8a96e" font-size="10" font-weight="600" text-anchor="end" class="mono">LIVE + SOURCE ↗</text>
  </g>

  <!-- 02 SOC Competency Radar -->
  <g>
    <rect x="540" y="256" width="308" height="240" rx="11" fill="#09090b" stroke="#27272a" stroke-width="1.2"/>
    <rect x="541" y="257" width="306" height="238" rx="10" fill="url(#radarGlow)"/>
    <text x="560" y="282" fill="#c8a96e" font-size="10" font-weight="600" letter-spacing="0.08em" class="mono">02 // SOC TELEMETRY</text>
    <text x="828" y="282" fill="#a1a1aa" font-size="10" text-anchor="end" class="mono">RADAR</text>

    <g transform="translate(702, 376)">
      <polygon points="0,-64 55.4,-32 55.4,32 0,64 -55.4,32 -55.4,-32" fill="none" stroke="#27272a" stroke-width="1"/>
      <polygon points="0,-48 41.6,-24 41.6,24 0,48 -41.6,24 -41.6,-24" fill="none" stroke="#27272a" stroke-width="0.9"/>
      <polygon points="0,-32 27.7,-16 27.7,16 0,32 -27.7,16 -27.7,-16" fill="none" stroke="#27272a" stroke-width="0.9"/>
      <line x1="0" y1="0" x2="0" y2="-64" stroke="#27272a"/>
      <line x1="0" y1="0" x2="55.4" y2="-32" stroke="#27272a"/>
      <line x1="0" y1="0" x2="55.4" y2="32" stroke="#27272a"/>
      <line x1="0" y1="0" x2="0" y2="64" stroke="#27272a"/>
      <line x1="0" y1="0" x2="-55.4" y2="32" stroke="#27272a"/>
      <line x1="0" y1="0" x2="-55.4" y2="-32" stroke="#27272a"/>

      <polygon points="0,-57.6 47.1,-27.2 44.3,25.6 0,48.0 -36.0,20.8 -38.8,-22.4"
               fill="#c8a96e" fill-opacity="0.24" stroke="#c8a96e" stroke-width="1.9" stroke-linejoin="round"/>
      <circle cx="0" cy="-57.6" r="3" fill="#c8a96e"/><circle cx="47.1" cy="-27.2" r="3" fill="#c8a96e"/>
      <circle cx="44.3" cy="25.6" r="3" fill="#c8a96e"/><circle cx="0" cy="48.0" r="3" fill="#c8a96e"/>
      <circle cx="-36.0" cy="20.8" r="3" fill="#c8a96e"/><circle cx="-38.8" cy="-22.4" r="3" fill="#c8a96e"/>

      <text x="0" y="-73" fill="#f5f2ec" font-size="10" font-weight="600" text-anchor="middle" class="mono">Wireshark 90%</text>
      <text x="61" y="-33" fill="#e4e4e7" font-size="9.5" text-anchor="start" class="mono">Nmap 85%</text>
      <text x="61" y="37" fill="#e4e4e7" font-size="9.5" text-anchor="start" class="mono">Linux 80%</text>
      <text x="0" y="79" fill="#e4e4e7" font-size="9.5" text-anchor="middle" class="mono">SIEM 75%</text>
      <text x="-60" y="37" fill="#d4d4d8" font-size="9.5" text-anchor="end" class="mono">Metasploit 65%</text>
      <text x="-60" y="-33" fill="#e4e4e7" font-size="9.5" text-anchor="end" class="mono">Snort 70%</text>
    </g>
    <text x="560" y="480" fill="#a1a1aa" font-size="10" class="mono">PCAP · Splunk · Suricata · MITRE</text>
  </g>

  <!-- ================= ROW 3: CREDENTIALS (308) + AEGISFLOW (516) (y=508..748) ================= -->
  <!-- 03 Credentials -->
  <g>
    <rect x="12" y="508" width="308" height="240" rx="11" fill="#09090b" stroke="#27272a" stroke-width="1.2"/>
    <text x="32" y="534" fill="#c8a96e" font-size="10" font-weight="600" letter-spacing="0.08em" class="mono">03 // CREDENTIALS</text>
    <text x="300" y="534" fill="#10b981" font-size="9.5" font-weight="600" text-anchor="end" class="mono">VERIFIED</text>
    <text x="32" y="559" fill="#f5f2ec" font-size="19" font-weight="700" letter-spacing="-0.02em" class="sans">Proof &amp; Timeline</text>

    <line x1="42" y1="581" x2="42" y2="695" stroke="#27272a" stroke-width="1.5"/>

    <circle cx="42" cy="581" r="4" fill="#c8a96e"/>
    <text x="56" y="585" fill="#f5f2ec" font-size="12" font-weight="600" class="sans">Loyola College Chennai</text>
    <text x="56" y="599" fill="#a1a1aa" font-size="9.5" class="mono">B.Sc. CS (24-UCS-047) · '24–'27</text>

    <circle cx="42" cy="619" r="3.5" fill="#38bdf8"/>
    <text x="56" y="623" fill="#f5f2ec" font-size="12" font-weight="600" class="sans">AWS Academy Graduate</text>
    <text x="56" y="637" fill="#a1a1aa" font-size="9.5" class="mono">Cloud Foundations · IAM / VPC '24</text>

    <circle cx="42" cy="657" r="3.5" fill="#818cf8"/>
    <text x="56" y="661" fill="#f5f2ec" font-size="12" font-weight="600" class="sans">Deloitte Australia Cyber</text>
    <text x="56" y="675" fill="#a1a1aa" font-size="9.5" class="mono">Forage Cyber Job Sim '24</text>

    <circle cx="42" cy="695" r="3.5" fill="#10b981"/>
    <text x="56" y="699" fill="#f5f2ec" font-size="12" font-weight="600" class="sans">HackerOne Researcher</text>
    <text x="56" y="713" fill="#10b981" font-size="9.5" class="mono">@karthikjr · AppSec &amp; Bug Bounty</text>

    <text x="300" y="732" fill="#c8a96e" font-size="10" font-weight="600" text-anchor="end" class="mono">RESUME PDF ↗</text>
  </g>

  <!-- 04 AegisFlow Codegeist 2026 -->
  <g>
    <rect x="332" y="508" width="516" height="240" rx="11" fill="#09090b" stroke="#27272a" stroke-width="1.2"/>
    <text x="352" y="534" fill="#c8a96e" font-size="10" font-weight="600" letter-spacing="0.08em" class="mono">04 // CODEGEIST 2026 SUBMISSION</text>
    <text x="828" y="534" fill="#10b981" font-size="9.5" font-weight="600" text-anchor="end" class="mono">RUNS ON ATLASSIAN · ZERO EGRESS</text>

    <text x="352" y="561" fill="#f5f2ec" font-size="20" font-weight="700" letter-spacing="-0.02em" class="sans">AegisFlow SOC War Room</text>
    <text x="352" y="580" fill="#d4d4d8" font-size="11.5" class="sans">Zero-egress Jira triage fusing Confluence v2, Teamwork Graph &amp; Claude.</text>

    <!-- Architecture Panel inside 04 -->
    <rect x="352" y="594" width="476" height="114" rx="8" fill="#0d0d11" stroke="#27272a"/>

    <!-- Blast Radius Arc Gauge -->
    <circle cx="404" cy="645" r="28" stroke="#1f1f23" stroke-width="5" fill="none"/>
    <circle cx="404" cy="645" r="28" stroke="#c8a96e" stroke-width="5" stroke-dasharray="165 176" stroke-linecap="round" transform="rotate(-90 404 645)" fill="none"/>
    <text x="404" y="646" fill="#f5f2ec" font-size="17" font-weight="800" text-anchor="middle" class="sans">94</text>
    <text x="404" y="658" fill="#a1a1aa" font-size="7" font-weight="700" text-anchor="middle" class="mono">BLAST SCORE</text>
    <text x="404" y="692" fill="#c8a96e" font-size="8.5" font-weight="600" text-anchor="middle" class="mono">MITRE TA0006</text>

    <!-- 4-Node Kinetic Pipeline -->
    <rect x="454" y="608" width="160" height="34" rx="6" fill="#131318" stroke="#3f3f46"/>
    <text x="534" y="622" fill="#f5f2ec" font-size="9.5" font-weight="600" text-anchor="middle" class="mono">JIRA TRIGGER</text>
    <text x="534" y="635" fill="#38bdf8" font-size="8.5" text-anchor="middle" class="mono">avi:jira:created</text>

    <line x1="614" y1="625" x2="646" y2="625" stroke="#c8a96e" stroke-width="1.5" class="dash"/>
    <rect x="646" y="608" width="168" height="34" rx="6" fill="#15120c" stroke="#c8a96e" stroke-opacity="0.6"/>
    <text x="730" y="622" fill="#c8a96e" font-size="9.5" font-weight="600" text-anchor="middle" class="mono">IN-TENANT CLAUDE LLM</text>
    <text x="730" y="635" fill="#d4d4d8" font-size="8.5" text-anchor="middle" class="mono">@forge/llm · 0 Egress</text>

    <line x1="730" y1="642" x2="730" y2="657" stroke="#10b981" stroke-width="1.5" class="dash"/>
    <rect x="454" y="657" width="160" height="34" rx="6" fill="#131318" stroke="#3f3f46"/>
    <text x="534" y="671" fill="#f5f2ec" font-size="9.5" font-weight="600" text-anchor="middle" class="mono">TEAMWORK GRAPH</text>
    <text x="534" y="684" fill="#a1a1aa" font-size="8.5" text-anchor="middle" class="mono">Responder Resolution</text>

    <line x1="646" y1="674" x2="614" y2="674" stroke="#10b981" stroke-width="1.5" class="dash"/>
    <rect x="646" y="657" width="168" height="34" rx="6" fill="#06281e" stroke="#10b981" stroke-opacity="0.5"/>
    <text x="730" y="671" fill="#34d399" font-size="9.5" font-weight="600" text-anchor="middle" class="mono">CLOSED-LOOP MCP</text>
    <text x="730" y="684" fill="#d4d4d8" font-size="8.5" text-anchor="middle" class="mono">6 Tools · KVS · SOC2</text>

    <text x="352" y="732" fill="#a1a1aa" font-size="10" class="mono">Atlassian Forge · Node 22 · UI Kit 2 · NIST SP 800-61</text>
    <text x="828" y="732" fill="#c8a96e" font-size="10" font-weight="600" text-anchor="end" class="mono">YOUTUBE + CODE ↗</text>
  </g>

  <!-- ================= ROW 4: EDGE AI + SECURITY LAB (412) + TECHNICAL ARSENAL (412) (y=760..946) ================= -->
  <!-- 05 Loyola AI + Web Security Workbench + Foodo -->
  <g>
    <rect x="12" y="760" width="412" height="186" rx="11" fill="#09090b" stroke="#27272a" stroke-width="1.2"/>
    <text x="32" y="786" fill="#10b981" font-size="10" font-weight="600" letter-spacing="0.08em" class="mono">05 // EDGE AI &amp; APPSEC SUITE</text>
    <text x="404" y="786" fill="#38bdf8" font-size="9.5" text-anchor="end" class="mono">PORTFOLIO V3 LIVE</text>

    <text x="32" y="811" fill="#f5f2ec" font-size="18.5" font-weight="700" letter-spacing="-0.02em" class="sans">Loyola AI &amp; Security Lab</text>
    <text x="32" y="831" fill="#d4d4d8" font-size="11.5" class="sans">Dual-LLM campus RAG (Groq + Gemini) on Cloudflare Pages,</text>
    <text x="32" y="847" fill="#d4d4d8" font-size="11.5" class="sans">6-in-1 Zero-Egress Security Workbench &amp; Foodo (PHP PDO).</text>

    <g transform="translate(32, 862)">
      <rect x="0" y="0" width="112" height="28" rx="6" fill="#101014" stroke="#27272a"/>
      <text x="56" y="18" fill="#f5f2ec" font-size="9.5" font-weight="600" text-anchor="middle" class="mono">Groq 3.1 LPU</text>
      <line x1="112" y1="14" x2="128" y2="14" stroke="#c8a96e" stroke-width="1.4" class="dash"/>
      <rect x="128" y="0" width="108" height="28" rx="6" fill="#101014" stroke="#38bdf8" stroke-opacity="0.5"/>
      <text x="182" y="18" fill="#38bdf8" font-size="9.5" font-weight="600" text-anchor="middle" class="mono">Gemini + RAG</text>
      <line x1="236" y1="14" x2="252" y2="14" stroke="#10b981" stroke-width="1.4" class="dash"/>
      <rect x="252" y="0" width="118" height="28" rx="6" fill="#101014" stroke="#10b981" stroke-opacity="0.5"/>
      <text x="311" y="18" fill="#34d399" font-size="9.5" font-weight="600" text-anchor="middle" class="mono">6-in-1 Lab + KB</text>
    </g>

    <text x="32" y="924" fill="#c8a96e" font-size="10" class="mono">JWT · HMAC · CSP · CSPRNG · FastAPI Scanner · Razorpay</text>
  </g>

  <!-- 06 Technical Arsenal 4x3 Vector Matrix -->
  <g>
    <rect x="436" y="760" width="412" height="186" rx="11" fill="#09090b" stroke="#27272a" stroke-width="1.2"/>
    <text x="456" y="786" fill="#38bdf8" font-size="10" font-weight="600" letter-spacing="0.08em" class="mono">06 // TECHNICAL ARSENAL</text>
    <text x="828" y="786" fill="#a1a1aa" font-size="9.5" text-anchor="end" class="mono">12 CORE TOOLS</text>
    <text x="456" y="811" fill="#f5f2ec" font-size="18.5" font-weight="700" letter-spacing="-0.02em" class="sans">Engineering &amp; SecOps Stack</text>

    <g transform="translate(456, 825)">
      <!-- Row 1 -->
      <g transform="translate(0, 0)">
        <rect x="0" y="0" width="86" height="29" rx="6" fill="#101014" stroke="#27272a"/>
        <rect x="8" y="7.5" width="13" height="13" rx="3" fill="#3178c6"/><text x="14.5" y="17" fill="#fff" font-size="7" font-weight="700" text-anchor="middle" class="mono">TS</text>
        <text x="26" y="18" fill="#e4e4e7" font-size="9.2" class="mono">TypeScript</text>

        <rect x="94" y="0" width="86" height="29" rx="6" fill="#101014" stroke="#27272a"/>
        <circle cx="107" cy="14.5" r="4.5" fill="#3572A5"/><circle cx="110" cy="14.5" r="2" fill="#f1e05a"/>
        <text x="119" y="18" fill="#e4e4e7" font-size="9.2" class="mono">Python 3</text>

        <rect x="188" y="0" width="86" height="29" rx="6" fill="#101014" stroke="#27272a"/>
        <ellipse cx="201" cy="14.5" rx="5.5" ry="2.2" stroke="#61DAFB" stroke-width="1.1"/><ellipse cx="201" cy="14.5" rx="5.5" ry="2.2" transform="rotate(60 201 14.5)" stroke="#61DAFB" stroke-width="1.1"/><circle cx="201" cy="14.5" r="1.4" fill="#61DAFB"/>
        <text x="213" y="18" fill="#e4e4e7" font-size="9.2" class="mono">React 19</text>

        <rect x="282" y="0" width="90" height="29" rx="6" fill="#101014" stroke="#27272a"/>
        <polygon points="296,8 301.5,11.2 301.5,17.8 296,21 290.5,17.8 290.5,11.2" stroke="#10b981" stroke-width="1.2" fill="none"/>
        <text x="308" y="18" fill="#e4e4e7" font-size="9.2" class="mono">Node.js</text>
      </g>
      <!-- Row 2 -->
      <g transform="translate(0, 36)">
        <rect x="0" y="0" width="86" height="29" rx="6" fill="#101014" stroke="#27272a"/>
        <circle cx="14" cy="14.5" r="5" stroke="#10b981" stroke-width="1.2" fill="none"/><path d="M12 14.5 L15 11.5 L14 14.5 L16 14.5 L13 17.5" stroke="#10b981" stroke-width="1.1"/>
        <text x="25" y="18" fill="#e4e4e7" font-size="9.2" class="mono">FastAPI</text>

        <rect x="94" y="0" width="86" height="29" rx="6" fill="#14110b" stroke="#c8a96e" stroke-opacity="0.55"/>
        <path d="M108 9 L113.5 18.5 H102.5 Z" stroke="#c8a96e" stroke-width="1.2" fill="none"/>
        <text x="119" y="18" fill="#c8a96e" font-size="9.2" font-weight="600" class="mono">Forge MCP</text>

        <rect x="188" y="0" width="86" height="29" rx="6" fill="#101014" stroke="#27272a"/>
        <circle cx="201" cy="14.5" r="5" stroke="#c8a96e" stroke-width="1.2" fill="none"/><circle cx="201" cy="14.5" r="1.8" fill="#c8a96e"/>
        <text x="212" y="18" fill="#e4e4e7" font-size="9.2" class="mono">Groq LLM</text>

        <rect x="282" y="0" width="90" height="29" rx="6" fill="#101014" stroke="#27272a"/>
        <path d="M291 17.5 Q296 10 301.5 17.5" stroke="#f97316" stroke-width="1.35" fill="none"/><circle cx="296" cy="11.5" r="1.4" fill="#f97316"/>
        <text x="307" y="18" fill="#e4e4e7" font-size="9.2" class="mono">Cloudflare</text>
      </g>
      <!-- Row 3 -->
      <g transform="translate(0, 72)">
        <rect x="0" y="0" width="86" height="29" rx="6" fill="#101014" stroke="#27272a"/>
        <path d="M9 18.5 C11 11, 15 10, 18 18.5" stroke="#38bdf8" stroke-width="1.3" fill="none"/>
        <text x="24" y="18" fill="#e4e4e7" font-size="9.2" class="mono">Wireshark</text>

        <rect x="94" y="0" width="86" height="29" rx="6" fill="#101014" stroke="#27272a"/>
        <path d="M108 9 L113.5 11.8 V15.5 C113.5 18.2 110.8 20 108 21 C105.2 20 102.5 18.2 102.5 15.5 V11.8 L108 9 Z" stroke="#a78bfa" stroke-width="1.2" fill="none"/>
        <text x="119" y="18" fill="#e4e4e7" font-size="9.2" class="mono">Suricata</text>

        <rect x="188" y="0" width="86" height="29" rx="6" fill="#101014" stroke="#27272a"/>
        <ellipse cx="201" cy="11.5" rx="5" ry="2" stroke="#818cf8" stroke-width="1.1"/><path d="M196 11.5 V17.2 C196 18.3 206 18.3 206 17.2 V11.5" stroke="#818cf8" stroke-width="1.1"/>
        <text x="213" y="18" fill="#e4e4e7" font-size="9.2" class="mono">MySQL PDO</text>

        <rect x="282" y="0" width="90" height="29" rx="6" fill="#101014" stroke="#27272a"/>
        <circle cx="294" cy="11.5" r="1.8" fill="#10b981"/><circle cx="294" cy="18" r="1.8" fill="#10b981"/><circle cx="300" cy="14.8" r="1.8" fill="#10b981"/><line x1="294" y1="13.3" x2="294" y2="16.2" stroke="#10b981" stroke-width="1.15"/><line x1="295.8" y1="12.5" x2="298.5" y2="14" stroke="#10b981" stroke-width="1.15"/>
        <text x="308" y="18" fill="#e4e4e7" font-size="9.2" class="mono">Git / CI</text>
      </g>
    </g>
  </g>

  <!-- ================= ROW 5: LIVE CONTRIBUTION TELEMETRY (y=958..1160) ================= -->
  <g>
    <rect x="12" y="958" width="836" height="202" rx="11" fill="#09090b" stroke="#27272a" stroke-width="1.2"/>
    <line x1="440" y1="976" x2="440" y2="1142" stroke="#1f1f23" stroke-width="1"/>

    <text x="32" y="986" fill="#c8a96e" font-size="10" font-weight="600" letter-spacing="0.1em" class="mono">07 // CONTRIBUTION CADENCE · 14W</text>
    <text x="414" y="986" fill="#f5f2ec" font-size="10.5" font-weight="600" text-anchor="end" class="mono">{html.escape(contrib['total_year'])} (1Y)</text>
    <line x1="32" y1="997" x2="414" y2="997" stroke="#1f1f23"/>

    {''.join(heatmap_rects)}

    <text x="32" y="1136" fill="#a1a1aa" font-size="9.5" class="mono">LESS</text>
    <rect x="64" y="1128" width="9" height="9" rx="2" fill="{HEATMAP_LEVELS[0]}" stroke="#27272a" stroke-width="0.6"/>
    <rect x="76" y="1128" width="9" height="9" rx="2" fill="{HEATMAP_LEVELS[1]}"/>
    <rect x="88" y="1128" width="9" height="9" rx="2" fill="{HEATMAP_LEVELS[2]}"/>
    <rect x="100" y="1128" width="9" height="9" rx="2" fill="{HEATMAP_LEVELS[3]}"/>
    <rect x="112" y="1128" width="9" height="9" rx="2" fill="{HEATMAP_LEVELS[4]}"/>
    <text x="128" y="1136" fill="#a1a1aa" font-size="9.5" class="mono">MORE</text>
    <text x="414" y="1136" fill="#a1a1aa" font-size="9.5" text-anchor="end" class="mono">{repo_info['repo_count']} PUBLIC REPOS</text>

    <text x="464" y="986" fill="#38bdf8" font-size="10" font-weight="600" letter-spacing="0.1em" class="mono">SOURCE BYTES // VELOCITY</text>
    <text x="826" y="986" fill="#a1a1aa" font-size="9.5" text-anchor="end" class="mono">{html.escape(updated_utc)}</text>
    <line x1="464" y1="997" x2="826" y2="997" stroke="#1f1f23"/>

    <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="4" fill="#18181b"/>
    <g clip-path="url(#langClip)">
      {''.join(bar_segments)}
    </g>
    {''.join(legend_items)}

    <line x1="464" y1="1072" x2="826" y2="1072" stroke="#1f1f23"/>
    <path d="{area_d}" fill="url(#sparkGrad)"/>
    <path d="{line_d}" fill="none" stroke="#c8a96e" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round"/>

    <text x="826" y="1092" fill="#a1a1aa" font-size="9.5" text-anchor="end" class="mono">14W ACTIVITY TREND</text>
    <text x="826" y="1107" fill="#10b981" font-size="9.5" font-weight="600" text-anchor="end" class="mono">CF 5M + ACTIONS SYNC</text>

    <line x1="464" y1="1118" x2="826" y2="1118" stroke="#1f1f23"/>
    <text x="464" y="1136" fill="#a1a1aa" font-size="9.5" class="mono">LATEST PUSH</text>
    <text x="826" y="1136" fill="#f5f2ec" font-size="10" font-weight="600" text-anchor="end" class="mono">{html.escape(latest_text)}</text>
  </g>

  <!-- ================= ROW 6: TERMINAL API FOOTER (y=1172..1224) ================= -->
  <g>
    <rect x="12" y="1172" width="836" height="52" rx="10" fill="#09090b" stroke="#27272a" stroke-width="1.2"/>
    <text x="32" y="1202" fill="#e4e4e7" font-size="11.5" class="mono"><tspan fill="#c8a96e" font-weight="700">$</tspan> curl -s https://karthikjr.web.app/api/profile.json</text>
    <circle cx="629" cy="1198" r="3" fill="#10b981" class="pulse"/>
    <text x="828" y="1202" fill="#10b981" font-size="10" font-weight="600" text-anchor="end" class="mono">HTTP 200 · RFC 9116 · JSON LIVE</text>
  </g>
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
