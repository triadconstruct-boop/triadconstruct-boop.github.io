"""Inspect committed collection freshness and request a bounded catch-up on main.

This is a second scheduling path, not a guarantee against a GitHub-wide scheduler
outage. The watcher never writes repository files or modifies schedules.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
from pathlib import Path

from .util import parse_time, utcnow

TARGETS = (
    ("y-and-y-autonomous.yml", "autonomy-status.json", 75, 60),
    ("worldwatch-east-coast-hourly.yml", "regional-us-releases.json", 120, 90),
)
ACTIVE = {"queued", "in_progress", "waiting", "pending", "requested"}


def collection_stamp(document: dict, filename: str):
    if filename == "autonomy-status.json":
        return document.get("last_live_poll") or (
            document.get("last_poll") if document.get("poll_mode") == "LIVE COLLECTION" else None)
    return document.get("last_success")


def decision(document: dict, filename: str, runs: list[dict], now: dt.datetime,
             overdue_minutes: int, cooldown_minutes: int) -> tuple[str, str]:
    stamp = collection_stamp(document, filename)
    age_minutes = (now - parse_time(stamp)).total_seconds() / 60
    if stamp and 0 <= age_minutes <= overdue_minutes:
        return "current", f"last live collection {age_minutes:.0f}m ago"
    reason = f"last live collection {age_minutes:.0f}m ago" if stamp and age_minutes >= 0 else "no valid live collection timestamp"
    if any(run.get("status") in ACTIVE for run in runs):
        return "wait", reason + "; an execution is already active"
    latest = max((parse_time(run.get("created_at")) for run in runs), default=None)
    if latest and (now - latest).total_seconds() / 60 < cooldown_minutes:
        return "wait", reason + "; recent execution cooldown"
    return "dispatch", reason + "; no active or recent execution"


def gh(*args: str) -> str:
    return subprocess.run(["gh", *args], check=True, text=True, capture_output=True).stdout


def main():
    repository = os.environ["GITHUB_REPOSITORY"]
    if os.environ.get("GITHUB_REF") != "refs/heads/main":
        raise SystemExit("Watchdog is restricted to main")
    summary = ["## Collection freshness watchdog", ""]
    errors = []
    for workflow, filename, overdue, cooldown in TARGETS:
        try:
            document = json.loads(gh("api", "-H", "Accept: application/vnd.github.raw+json",
                                     f"repos/{repository}/contents/data/{filename}?ref=main"))
            runs = json.loads(gh("api", f"repos/{repository}/actions/workflows/{workflow}/runs?branch=main&per_page=30"))["workflow_runs"]
            action, reason = decision(document, filename, runs, utcnow(), overdue, cooldown)
            if action != "current":
                print(f"::warning title=Collection overdue ({workflow})::{reason}")
            if action == "dispatch":
                gh("workflow", "run", workflow, "--repo", repository, "--ref", "main")
                reason += "; catch-up requested"
            summary.append(f"- **{workflow}**: {action} — {reason}")
        except (subprocess.CalledProcessError, ValueError, KeyError) as exc:
            # Fail closed: no blind dispatch when API evidence is inaccessible.
            errors.append(workflow)
            summary.append(f"- **{workflow}**: inspection/dispatch failed ({type(exc).__name__}); review permissions and logs")
            print(f"::error title=Watchdog check failed::{workflow}: {type(exc).__name__}")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a") as f:
            f.write("\n".join(summary) + "\n")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
