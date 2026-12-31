#!/usr/bin/env python3
"""Run the remaining 13 iPod 17-track reviews via Codex (ChatGPT Business trial).

Sequential, one unit at a time. Prompts are passed as argv to
`codex exec --sandbox workspace-write <prompt>` with stdin=DEVNULL
(Codex waits for stdin EOF; a piped stdin would hang it).

Outputs: ~/workspace/ipod18-review-codex-17-<unit>.md (stdout final response).
Skips units whose output already holds substantive review text (>1000 chars
and no "(EMPTY OUTPUT" marker).
Stops immediately on rate-limit / credit / auth errors.
No timeout (per task instructions).
"""
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

PROJECT = Path.home() / "workspace" / "ipod-touch7-ios18-port"
WORKSPACE = Path.home() / "workspace"
# Fixed Codex: image binary + downloaded codex-code-mode-host side by side.
# The image /opt/hatch-image/bin/codex has no host beside it (read-only dir)
# and runs tool-less; this copy has working tools (verified 2026-12-31).
CODEX = "/usr/bin/codex"  # task-specified binary (0.180.0, tools verified working 2026-12-31)

UNITS = [
    "15files-d1",
    "15files-d2",
]  # remaining 2 units only; the other 11 are done
UNITS_ALL = [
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
    "cx17-review-run-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S") + ".log"
)

# Sandbox per user instruction 2026-12-31 14:47 JST: danger-full-access for
# the remaining units (web verification is mandatory).
SANDBOX = "danger-full-access"

# Stop signals are checked ONLY when codex exits non-zero: with rc==0 and
# non-empty stdout the review succeeded, whatever words appear in the
# agent trace (a bare "429" substring or "credit" in file contents caused
# two false stops before this fix).
STOP_PHRASES = (
    "429", "rate limit", "rate_limit", "quota exceeded",
    "insufficient_quota", "insufficient credits",
    "authentication failed", "unauthorized", "not logged in",
    "RESOURCE_EXHAUSTED",
)


def log(msg: str) -> None:
    line = f"[{datetime.now(timezone.utc).isoformat()}] {msg}"
    print(line, flush=True)
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def out_path(unit: str) -> Path:
    return WORKSPACE / f"ipod18-review-codex-17-{unit}.md"


def already_done(unit: str) -> bool:
    p = out_path(unit)
    if not p.exists():
        return False
    text = p.read_text(encoding="utf-8")
    if "(EMPTY OUTPUT" in text or "(STOPPED" in text:
        return False
    return len(text.strip()) > 1000


def web_ok() -> bool:
    """Per user instruction: verify web reachability before each unit."""
    try:
        proc = subprocess.run(
            ["curl", "-sI", "--max-time", "15", "https://github.com"],
            capture_output=True, text=True, timeout=30,
        )
        ok = proc.returncode == 0 and "200" in (proc.stdout or "")
        log(f"web check github.com: {'OK' if ok else 'FAILED'}")
        return ok
    except Exception as exc:  # noqa: BLE001
        log(f"web check exception: {exc}")
        return False


def run_unit(unit: str) -> str:
    """Returns 'done', 'empty', or 'stop' (rate-limit/credit/auth error)."""
    if not web_ok():
        log(f"{unit}: WEB UNREACHABLE — stopping run, do not proceed without web")
        return "stop"
    prompt_path = PROJECT / "logs" / f"ds17-review-prompt-{unit}.md"
    if not prompt_path.exists():
        log(f"{unit}: PROMPT MISSING {prompt_path}")
        return "empty"
    prompt = prompt_path.read_text(encoding="utf-8")
    log(f"{unit}: starting codex exec (prompt {len(prompt)} chars)")
    t0 = time.time()
    proc = subprocess.run(
        [str(CODEX), "exec", "--sandbox", SANDBOX, prompt],
        cwd=str(PROJECT),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
    )
    elapsed = time.time() - t0
    stdout = proc.stdout or ""
    stderr = proc.stderr or ""
    log(f"{unit}: rc={proc.returncode} elapsed={elapsed:.0f}s "
        f"stdout={len(stdout)} chars stderr={len(stderr)} chars")
    text = stdout.strip()
    if proc.returncode == 0 and text:
        out_path(unit).write_text(text, encoding="utf-8")
        log(f"{unit}: DONE ({len(text)} chars)")
        return "done"
    # Non-zero exit or empty stdout: inspect stderr for a real API/auth
    # failure before deciding to stop (words in the agent trace alone are
    # not an error — the review text is never scanned for stop phrases).
    err_lower = stderr.lower()
    if any(p in err_lower for p in STOP_PHRASES):
        log(f"{unit}: STOP PHRASE HIT (rc={proc.returncode}) — "
            f"stderr tail: {stderr[-500:]}")
        out_path(unit).write_text(
            f"# Codex review: 17-track {unit}\n\n(STOPPED — rate-limit/credit/auth error)\n\n```\n{stderr[-2000:]}\n```\n",
            encoding="utf-8",
        )
        return "stop"
    log(f"{unit}: failed without stop signal (rc={proc.returncode}) — "
        f"stderr tail: {stderr[-500:]}")
    return "empty"


def main() -> int:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    log(f"codex 17-track review run start; units={len(UNITS)}")
    results = {}
    for unit in UNITS:
        if already_done(unit):
            log(f"{unit}: already done, skipping")
            results[unit] = "done"
            continue
        status = run_unit(unit)
        results[unit] = status
        if status == "stop":
            log("STOPPING run on rate-limit/credit/auth error")
            for u in UNITS:
                results.setdefault(u, "pending")
            break
    done = [u for u, r in results.items() if r == "done"]
    empty = [u for u, r in results.items() if r == "empty"]
    pending = [u for u, r in results.items() if r == "pending"]
    stopped = [u for u, r in results.items() if r == "stop"]
    log(f"SUMMARY done={len(done)} {done} empty={len(empty)} {empty} "
        f"stop={stopped} pending={len(pending)} {pending}")
    return 0 if not empty and not stopped and not pending else 1


if __name__ == "__main__":
    sys.exit(main())
