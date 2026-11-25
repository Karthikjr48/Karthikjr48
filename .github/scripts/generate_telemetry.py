#!/usr/bin/env python3
"""Generate dark/light GitHub telemetry SVG cards directly from GitHub REST API data."""

from __future__ import annotations

import html
import json
import os
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

USERNAME = os.environ.get("GITHUB_USERNAME", "Karthikjr48")
OUT_DIR = Path(__file__).resolve().parents[2] / "assets"

LANG_COLORS = {
    "JavaScript": "#f1e05a",
    "TypeScript": "#3178c6",
    "Python": "#3572A5",
    "HTML": "#e34c26",
    "CSS": "#563d7c",
    "PHP": "#4F5D95",
    "Shell": "#89e051",
}
FALLBACK_COLOR = "#8b949e"

THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "bg": "#0d1117",
        "header": "#161b22",
        "border": "#30363d",
        "divider": "#21262d",
        "text": "#e6edf3",
        "muted": "#8b949e",
        "subtle": "#6e7681",
        "accent": "#58a6ff",
        "track": "#21262d",
    },
    "light": {
        "bg": "#ffffff",
        "header": "#f6f8fa",
        "border": "#d0d7de",
        "divider": "#eaeef2",
        "text": "#1f2328",
        "muted": "#656d76",
        "subtle": "#6e7781",
        "accent": "#0969da",
        "track": "#eaeef2",
    },
}


def github_get(url: str, token: str | None) -> Any:
    """Perform a standard GitHub API GET request with optional bearer token."""
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{USERNAME}-telemetry-generator",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def collect_metrics() -> dict[str, Any]:
    """Collect real profile, repository, and byte-level language metrics."""
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    user = github_get(f"https://api.github.com/users/{USERNAME}", token)
    repos = github_get(
        f"https://api.github.com/users/{USERNAME}/repos?sort=pushed&per_page=100",
        token,
    )

    non_fork_repos = [r for r in repos if not r.get("fork")]
    total_stars = sum(int(r.get("stargazers_count", 0)) for r in non_fork_repos)
    total_forks = sum(int(r.get("forks_count", 0)) for r in non_fork_repos)

    lang_bytes: dict[str, int] = {}
    for repo in non_fork_repos:
        langs_url = repo.get("languages_url")
        if not langs_url:
            continue
        repo_langs = github_get(langs_url, token)
        for lang, size in repo_langs.items():
            lang_bytes[lang] = lang_bytes.get(lang, 0) + int(size)

    total_bytes = sum(lang_bytes.values()) or 1
    sorted_langs = sorted(lang_bytes.items(), key=lambda item: item[1], reverse=True)
    top_langs = [
        {
            "name": name,
            "pct": (size / total_bytes) * 100.0,
            "color": LANG_COLORS.get(name, FALLBACK_COLOR),
        }
        for name, size in sorted_langs[:5]
    ]

    latest_repo = non_fork_repos[0]["name"] if non_fork_repos else USERNAME
    latest_push = (
        non_fork_repos[0].get("pushed_at", "")[:10] if non_fork_repos else "N/A"
    )
    updated_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    return {
        "public_repos": int(user.get("public_repos", len(non_fork_repos))),
        "stars": total_stars,
        "forks": total_forks,
        "followers": int(user.get("followers", 0)),
        "latest_repo": latest_repo,
        "latest_push": latest_push,
        "top_langs": top_langs,
        "updated_utc": updated_utc,
    }


def render_svg(metrics: dict[str, Any], theme_name: str) -> str:
    """Render a clean GitHub-native telemetry SVG for the given theme."""
    t = THEMES[theme_name]
    bar_x = 26
    bar_width = 368
    bar_y = 56
    bar_height = 8

    # Build proportional stacked bar segments
    segments: list[str] = []
    cursor = float(bar_x)
    top_langs: list[dict[str, Any]] = metrics["top_langs"]
    top_sum = sum(item["pct"] for item in top_langs) or 1.0
    for idx, lang in enumerate(top_langs):
        seg_w = (lang["pct"] / top_sum) * bar_width
        if idx == len(top_langs) - 1:
            seg_w = max(0.0, (bar_x + bar_width) - cursor)
        segments.append(
            f'<rect x="{cursor:.2f}" y="{bar_y}" width="{seg_w:.2f}" height="{bar_height}" '
            f'fill="{lang["color"]}"/>'
        )
        cursor += seg_w

    # Build 2-column language legend rows
    legend_rows: list[str] = []
    for idx, lang in enumerate(top_langs):
        col = idx % 2
        row = idx // 2
        lx = 26 + (col * 192)
        ly = 88 + (row * 22)
        legend_rows.append(
            f'<circle cx="{lx + 4}" cy="{ly - 4}" r="4" fill="{lang["color"]}"/>'
            f'<text x="{lx + 14}" y="{ly}" fill="{t["text"]}" font-size="11.5" class="mono">'
            f'{html.escape(lang["name"])}</text>'
            f'<text x="{lx + 170}" y="{ly}" fill="{t["muted"]}" font-size="11.5" text-anchor="end" class="mono">'
            f'{lang["pct"]:.1f}%</text>'
        )

    kv_rows_data = [
        ("PUBLIC REPOS", str(metrics["public_repos"])),
        ("STARS / FORKS", f'{metrics["stars"]} / {metrics["forks"]}'),
        ("LATEST ACTIVE REPO", str(metrics["latest_repo"])),
        ("LAST CODE PUSH", str(metrics["latest_push"])),
    ]
    kv_rows: list[str] = []
    for idx, (label, value) in enumerate(kv_rows_data):
        ry = 62 + (idx * 24)
        val_color = t["accent"] if idx == 2 else t["text"]
        kv_rows.append(
            f'<text x="446" y="{ry}" fill="{t["muted"]}" font-size="11" letter-spacing="0.04em" class="mono">{html.escape(label)}</text>'
            f'<text x="814" y="{ry}" fill="{val_color}" font-size="12" font-weight="600" text-anchor="end" class="mono">{html.escape(value)}</text>'
        )

    return f"""<svg width="840" height="156" viewBox="0 0 840 156" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="GitHub Repository and Language Telemetry">
  <style>
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace; }}
  </style>
  <defs>
    <clipPath id="langBarClip-{theme_name}">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_width}" height="{bar_height}" rx="4"/>
    </clipPath>
  </defs>

  <rect x="0.5" y="0.5" width="839" height="155" rx="8" fill="{t['bg']}" stroke="{t['border']}"/>
  <rect x="0.5" y="0.5" width="839" height="36" rx="8" fill="{t['header']}"/>
  <rect x="0.5" y="28" width="839" height="9" fill="{t['header']}"/>
  <line x1="0" y1="37" x2="840" y2="37" stroke="{t['border']}" stroke-width="1"/>
  <line x1="420" y1="37" x2="420" y2="155" stroke="{t['divider']}" stroke-width="1"/>

  <text x="26" y="23" fill="{t['muted']}" font-size="11" letter-spacing="0.06em" class="mono">LANGUAGE FOOTPRINT (PUBLIC SOURCE BYTES)</text>
  <text x="446" y="23" fill="{t['muted']}" font-size="11" letter-spacing="0.06em" class="mono">GITHUB TELEMETRY</text>
  <text x="814" y="23" fill="{t['subtle']}" font-size="10.5" text-anchor="end" class="mono">{html.escape(metrics['updated_utc'])}</text>

  <rect x="{bar_x}" y="{bar_y}" width="{bar_width}" height="{bar_height}" rx="4" fill="{t['track']}"/>
  <g clip-path="url(#langBarClip-{theme_name})">
    {''.join(segments)}
  </g>

  {''.join(legend_rows)}
  {''.join(kv_rows)}
</svg>
"""


def main() -> None:
    """Fetch metrics and write dark and light telemetry SVGs."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    metrics = collect_metrics()
    for theme in ("dark", "light"):
        svg_path = OUT_DIR / f"telemetry-{theme}.svg"
        svg_path.write_text(render_svg(metrics, theme), encoding="utf-8")
        print(f"Wrote {svg_path}")


if __name__ == "__main__":
    main()
