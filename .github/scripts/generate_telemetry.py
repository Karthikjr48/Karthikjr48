#!/usr/bin/env python3
"""Generate self-hosted Obsidian Bento telemetry SVG from live GitHub contributions & repo languages."""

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
OUT_PATH = Path(__file__).resolve().parents[2] / "assets" / "telemetry-bento.svg"

LANG_COLORS = {
    "JavaScript": "#f1e05a",
    "TypeScript": "#38bdf8",
    "Python": "#3572A5",
    "PHP": "#818cf8",
    "CSS": "#c8a96e",
    "HTML": "#f97316",
    "Shell": "#10b981",
}
FALLBACK_COLOR = "#71717a"

HEATMAP_LEVELS = {
    0: "#18181b",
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
        "User-Agent": f"{USERNAME}-bento-telemetry",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return json.loads(http_get_text(url, headers))


def fetch_contributions() -> dict[str, Any]:
    """Parse real daily contribution cells from GitHub public contribution calendar."""
    try:
        raw = http_get_text(
            f"https://github.com/users/{USERNAME}/contributions",
            {"User-Agent": f"{USERNAME}-bento-telemetry"},
        )
        cells = re.findall(r'data-date="([^"]+)"[^>]*data-level="([0-4])"', raw)
        cells_sorted = sorted(cells, key=lambda item: item[0])
        total_match = re.search(r"([0-9,]+)\s+contributions\s+in\s+the\s+last\s+year", raw)
        total_year = total_match.group(1) if total_match else str(len([c for c in cells_sorted if c[1] != "0"]))
        # Keep trailing 14 weeks (98 days) aligned to full-width columns
        recent = cells_sorted[-98:]
        active_days = sum(1 for _, lvl in cells_sorted if int(lvl) > 0)
        return {"total_year": total_year, "active_days": active_days, "cells": recent}
    except Exception:
        return {"total_year": "N/A", "active_days": 0, "cells": []}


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
    return {"top_langs": top_langs, "latest_repo": latest_repo, "latest_push": latest_push}


def render_svg(contrib: dict[str, Any], repo_info: dict[str, Any]) -> str:
    """Build 860x192 Bento telemetry SVG matching hero/project cards."""
    cells: list[tuple[str, int]] = [(d, int(l)) for d, l in contrib["cells"]]
    heatmap_rects: list[str] = []
    start_x = 26
    start_y = 60
    step_x = 27.6
    step_y = 15.2
    rect_w = 19.0
    rect_h = 11.4

    for idx, (date_str, lvl) in enumerate(cells):
        col = idx // 7
        row = idx % 7
        cx = start_x + (col * step_x)
        cy = start_y + (row * step_y)
        fill = HEATMAP_LEVELS.get(lvl, HEATMAP_LEVELS[0])
        stroke = "#c8a96e" if lvl == 4 else "#27272a"
        stroke_op = "0.7" if lvl == 4 else "0.55"
        heatmap_rects.append(
            f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{rect_w:.1f}" height="{rect_h:.1f}" rx="3" '
            f'fill="{fill}" stroke="{stroke}" stroke-opacity="{stroke_op}" stroke-width="0.6">'
            f'<title>{html.escape(date_str)}: level {lvl}</title></rect>'
        )

    # Right column: Language footprint bar + top 5 breakdown
    bar_x = 468
    bar_y = 66
    bar_w = 364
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
        col = idx % 2
        row = idx // 2
        lx = 468 + (col * 188)
        ly = 98 + (row * 21)
        legend_items.append(
            f'<circle cx="{lx + 4}" cy="{ly - 4}" r="3.5" fill="{lang["color"]}"/>'
            f'<text x="{lx + 14}" y="{ly}" fill="#e4e4e7" font-size="11" class="mono">{html.escape(lang["name"])}</text>'
            f'<text x="{lx + 168}" y="{ly}" fill="#71717a" font-size="11" text-anchor="end" class="mono">{lang["pct"]:.1f}%</text>'
        )

    updated_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    latest_text = f'{repo_info["latest_repo"]} ({repo_info["latest_push"]})'

    return f"""<svg width="860" height="196" viewBox="0 0 860 196" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Live GitHub Contribution Cadence and Language Footprint">
  <style>
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace; }}
  </style>
  <defs>
    <clipPath id="langClip">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="4"/>
    </clipPath>
  </defs>

  <rect x="0.75" y="0.75" width="858.5" height="194.5" rx="12" fill="#09090b" stroke="#27272a" stroke-width="1.5"/>
  <line x1="442" y1="22" x2="442" y2="174" stroke="#1f1f23" stroke-width="1"/>

  <!-- Left Header -->
  <text x="26" y="34" fill="#c8a96e" font-size="10" font-weight="600" letter-spacing="0.1em" class="mono">CONTRIBUTION CADENCE // 14W</text>
  <text x="414" y="34" fill="#e4e4e7" font-size="10.5" font-weight="600" text-anchor="end" class="mono">{html.escape(contrib['total_year'])} (1Y)</text>
  <line x1="26" y1="46" x2="414" y2="46" stroke="#1f1f23"/>

  <!-- 25-Week Heatmap -->
  {''.join(heatmap_rects)}

  <!-- Bottom Left Micro Legend -->
  <text x="26" y="182" fill="#71717a" font-size="9.5" class="mono">LESS</text>
  <rect x="58" y="174" width="9" height="9" rx="2" fill="{HEATMAP_LEVELS[0]}" stroke="#27272a" stroke-width="0.6"/>
  <rect x="70" y="174" width="9" height="9" rx="2" fill="{HEATMAP_LEVELS[1]}"/>
  <rect x="82" y="174" width="9" height="9" rx="2" fill="{HEATMAP_LEVELS[2]}"/>
  <rect x="94" y="174" width="9" height="9" rx="2" fill="{HEATMAP_LEVELS[3]}"/>
  <rect x="106" y="174" width="9" height="9" rx="2" fill="{HEATMAP_LEVELS[4]}"/>
  <text x="122" y="182" fill="#71717a" font-size="9.5" class="mono">MORE</text>
  <text x="414" y="182" fill="#71717a" font-size="9.5" text-anchor="end" class="mono">SOURCE: GITHUB.COM/{USERNAME.upper()}</text>

  <!-- Right Header -->
  <text x="468" y="34" fill="#38bdf8" font-size="10" font-weight="600" letter-spacing="0.1em" class="mono">SOURCE BYTES // STACK</text>
  <text x="832" y="34" fill="#71717a" font-size="9.5" text-anchor="end" class="mono">{html.escape(updated_utc)}</text>
  <line x1="468" y1="46" x2="832" y2="46" stroke="#1f1f23"/>

  <!-- Proportional Language Bar -->
  <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="4" fill="#18181b"/>
  <g clip-path="url(#langClip)">
    {''.join(bar_segments)}
  </g>

  {''.join(legend_items)}

  <line x1="468" y1="158" x2="832" y2="158" stroke="#1f1f23"/>
  <text x="468" y="177" fill="#71717a" font-size="10" class="mono">LATEST PUSH</text>
  <text x="832" y="177" fill="#e4e4e7" font-size="10.5" font-weight="600" text-anchor="end" class="mono">{html.escape(latest_text)}</text>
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
