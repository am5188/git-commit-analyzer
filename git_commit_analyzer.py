#!/usr/bin/env python3
"""Analyze a git repository's commit history and produce structured reports.

Outputs JSON + optional HTML visualization: commit counts, author stats,
activity by day/week, file-change hotspots.

Usage:
    git_commit_analyzer.py <repo-path> [-o out.json] [--html out.html]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path


def git(repo: Path, *args: str, max_lines: int | None = None) -> list[str]:
    cmd = ["git", "-C", str(repo), *args]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr[:300]}")
    lines = proc.stdout.splitlines()
    return lines if max_lines is None else lines[:max_lines]


def analyze(repo: Path) -> dict:
    if not (repo / ".git").exists():
        raise RuntimeError(f"not a git repo: {repo}")

    commits = git(repo, "log", "--pretty=%H|%an|%ae|%aI|%s", max_lines=2000)
    total = len(commits)

    authors: Counter[str] = Counter()
    by_date: Counter[str] = Counter()
    by_week: Counter[str] = Counter()
    by_hour: Counter[int] = Counter()
    files: Counter[str] = Counter()
    subjects: list[dict] = []

    for line in commits:
        parts = line.split("|", 4)
        if len(parts) < 5:
            continue
        _h, author, email, iso, subject = parts
        authors[author] += 1
        try:
            dt = datetime.fromisoformat(iso)
            by_date[dt.strftime("%Y-%m-%d")] += 1
            by_week[dt.strftime("%Y-W%W")] += 1
            by_hour[dt.hour] += 1
        except ValueError:
            pass
        subjects.append({"author": author, "email": email, "subject": subject, "date": iso})

    # file change hotspots (top 200 by weight)
    if total:
        raw = git(repo, "log", "--pretty=", "--name-only", max_lines=3000)
        for f in raw:
            if f.strip():
                files[f.strip()] += 1

    return {
        "repo": str(repo),
        "total_commits": total,
        "authors": dict(authors.most_common(20)),
        "commits_by_date": dict(sorted(by_date.items())),
        "commits_by_week": dict(sorted(by_week.items())),
        "commits_by_hour": dict(sorted(by_hour.items())),
        "file_hotspots": dict(files.most_common(20)),
        "recent_commits": subjects[:10],
        "generated_at": datetime.utcnow().isoformat() + "Z",
    }


def render_html(data: dict) -> str:
    def bar_chart(series: dict, title: str, limit: int = 15) -> str:
        items = sorted(series.items())[-limit:]
        if not items:
            return f"<h3>{title}</h3><p>(empty)</p>"
        mx = max(v for _, v in items) or 1
        rows = []
        for k, v in items:
            w = int(v / mx * 100)
            rows.append(
                f'<div style="display:flex;align-items:center;gap:8px;">'
                f'<span style="width:110px;text-align:right;font:12px monospace;">{k}</span>'
                f'<div style="background:#4f8cff;height:14px;width:{w}%;border-radius:3px;"></div>'
                f'<span style="font:12px monospace;">{v}</span></div>'
            )
        return f"<h3>{title}</h3>{''.join(rows)}"

    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Commit analysis</title></head>
<body style="font-family:system-ui;max-width:900px;margin:40px auto;background:#111;color:#ddd;padding:20px;">
<h1>Commit History Analysis</h1>
<p>Repo: <code>{data['repo']}</code> — total commits: <b>{data['total_commits']}</b></p>
{bar_chart(data['commits_by_date'], 'Commits per day')}
{bar_chart(data['commits_by_week'], 'Commits per week')}
{bar_chart(data['commits_by_hour'], 'Commits by hour (UTC)')}
<h3>File hotspots</h3>
<ul>{''.join(f'<li><code>{k}</code> × {v}</li>' for k, v in list(data['file_hotspots'].items())[:15])}</ul>
<h3>Authors</h3>
<ul>{''.join(f'<li>{k}: {v}</li>' for k, v in list(data['authors'].items())[:15])}</ul>
</body></html>"""


def main() -> int:
    ap = argparse.ArgumentParser(description="Analyze git commit history")
    ap.add_argument("repo", help="path to git repository")
    ap.add_argument("-o", "--output", help="write JSON report to file")
    ap.add_argument("--html", help="write HTML visualization to file")
    args = ap.parse_args()

    try:
        data = analyze(Path(args.repo))
    except RuntimeError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    out = json.dumps(data, indent=2, ensure_ascii=False)
    if args.output:
        Path(args.output).write_text(out, encoding="utf-8")
    else:
        print(out)
    if args.html:
        Path(args.html).write_text(render_html(data), encoding="utf-8")
        print(f"html -> {args.html}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
