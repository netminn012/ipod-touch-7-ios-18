#!/usr/bin/env python3
"""Resume driver for the 17-track DeepSeek review (remaining 13 units).

Rebuilt 2026-12-31 after the /tmp driver (driver3) was lost in a VM
replacement. Same parameters as driver3: max_tokens 16000, 300s between
tries, up to 3 tries per unit.

Usage: python3 scripts/ds17-review-resume.py
  - Runs from the project directory ~/workspace/ipod-touch7-ios18-port.
  - Prompt files: logs/ds17-review-prompt-<unit>.md
  - Outputs: ~/workspace/ipod18-review-deepseek-17-<unit>.json (raw runner
    output) and .md (extracted review text, only when non-empty).
  - Skips units whose .md output already holds non-empty text.
  - Global deadline: 3h from start. On expiry, stops and prints a summary.
  - Exit 0 = all 13 done; exit 1 = some units still blocked/failed.
"""
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

PROJECT = Path.home() / "workspace" / "ipod-touch7-ios18-port"
WORKSPACE = Path.home() / "workspace"
RUNNER = WORKSPACE / "run-openrouter-review.py"
MODEL = "deepseek/deepseek-v4.1-flash-1214"
MAX_TOKENS = 16000
GAP_SECS = 300
MAX_TRIES = 3
DEADLINE_SECS = 3 * 3600

UNITS = [
    "17prep-b1",
    "se2-a1",
    "se2-a2",
    "se2-b1",
    "se2-b2",
    "stage17-script-a",
    "stage17-script-b",
    "stage17-rb",
    "stage18-script-a",
    "stage18-script-b",
    "stage18-rb",
    "15files-d1",
    "15files-d2",
]

LOG_PATH = PROJECT / "logs" / (
    "ds17-review-resume-"
    + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S") + ".log"
)


def log(msg: str) -> None:
    line = f"[{datetime.now(timezone.utc).isoformat()}] {msg}"
    print(line, flush=True)
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def out_paths(unit: str):
    return (
        WORKSPACE / f"ipod18-review-deepseek-17-{unit}.json",
        WORKSPACE / f"ipod18-review-deepseek-17-{unit}.md",
    )


def already_done(unit: str) -> bool:
    # Failure records are NOT empty files: they hold a header plus
    # "(EMPTY OUTPUT — review failed)". Only substantive review text counts.
    _, md = out_paths(unit)
    if not md.exists():
        return False
    text = md.read_text(encoding="utf-8")
    if "(EMPTY OUTPUT" in text:
        return False
    return len(text.strip()) > 1000


def run_unit(unit: str, deadline: float) -> str:
    """Returns 'done', 'blocked', or 'failed'."""
    prompt = PROJECT / "logs" / f"ds17-review-prompt-{unit}.md"
    json_path, md_path = out_paths(unit)
    if not prompt.exists():
        log(f"{unit}: PROMPT MISSING {prompt} -> failed")
        return "failed"
    for attempt in range(1, MAX_TRIES + 1):
        if time.time() > deadline:
            log(f"{unit}: global deadline reached, stopping")
            return "failed"
        log(f"{unit}: attempt {attempt}/{MAX_TRIES}")
        try:
            proc = subprocess.run(
                [sys.executable, str(RUNNER), MODEL, str(prompt), str(MAX_TOKENS)],
                capture_output=True, text=True, timeout=600,
            )
        except subprocess.TimeoutExpired:
            log(f"{unit}: runner timed out (600s) -> retry")
            time.sleep(GAP_SECS)
            continue
        raw = proc.stdout.strip()
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            log(f"{unit}: unparsable runner output (rc={proc.returncode}): {raw[:300]}")
            if attempt < MAX_TRIES:
                time.sleep(GAP_SECS)
            continue
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        if data.get("http_status"):
            log(f"{unit}: HTTP {data['http_status']} "
                f"{str(data.get('error_body', ''))[:200]}")
            if attempt < MAX_TRIES:
                time.sleep(GAP_SECS)
            continue
        text = (data.get("text") or "").strip()
        usage = data.get("usage") or {}
        log(f"{unit}: usage={usage}")
        if text:
            with open(md_path, "w", encoding="utf-8") as f:
                f.write(text)
            log(f"{unit}: DONE ({len(text)} chars)")
            return "done"
        log(f"{unit}: empty text (reasoning-only burn) -> retry")
        if attempt < MAX_TRIES:
            time.sleep(GAP_SECS)
    log(f"{unit}: all {MAX_TRIES} attempts exhausted -> blocked")
    return "blocked"


def main() -> int:
    start = time.time()
    deadline = start + DEADLINE_SECS
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    log(f"resume driver start; units={len(UNITS)} deadline=3h")
    results = {}
    for unit in UNITS:
        if already_done(unit):
            log(f"{unit}: already done, skipping")
            results[unit] = "done"
            continue
        results[unit] = run_unit(unit, deadline)
        if time.time() > deadline:
            log("global deadline reached, stopping remaining units")
            for u in UNITS:
                results.setdefault(u, "failed")
            break
        # gap between units (not after the last one)
        if unit != UNITS[-1] and results[unit] == "done":
            log(f"gap {GAP_SECS}s before next unit")
            time.sleep(GAP_SECS)
    done = [u for u, r in results.items() if r == "done"]
    blocked = [u for u, r in results.items() if r == "blocked"]
    failed = [u for u, r in results.items() if r == "failed"]
    log(f"SUMMARY done={len(done)} {done} blocked={len(blocked)} {blocked} "
        f"failed={len(failed)} {failed} elapsed={time.time() - start:.0f}s")
    return 0 if not blocked and not failed else 1


if __name__ == "__main__":
    if "-h" in sys.argv or "--help" in sys.argv:
        print(__doc__)
        sys.exit(0)
    sys.exit(main())
