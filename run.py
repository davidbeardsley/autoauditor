#!/usr/bin/env python3
"""Code Auditor — autonomous codebase maintenance scanner.

    python run.py /path/to/repo
    python run.py /path/to/repo --diff
    python run.py /path/to/repo --provider codex
"""

from __future__ import annotations

import argparse
import difflib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
AUDITS_DIR = ROOT / "audits"


def _find_cli(name):
    """Find CLI on PATH or common install locations."""
    found = shutil.which(name)
    if found:
        return found
    appdata = os.environ.get("APPDATA", "")
    if appdata:
        for ext in (".cmd", ".exe"):
            p = Path(appdata) / "npm" / f"{name}{ext}"
            if p.exists():
                return str(p)
    return name


# -- Prompt ----------------------------------------------------------------

AUDITOR = """\
You are an autonomous code auditor. Your job is to deeply scan a codebase
and produce a structured markdown report of everything worth fixing.

## What to scan for

- **Dead code**: unused imports, unreachable functions, commented-out blocks
- **Import drift**: inconsistent import styles, circular dependencies
- **Stale config**: outdated settings, unused env vars, orphaned config files
- **API drift**: function signatures that don't match their call sites
- **Duplication**: near-identical logic that should be consolidated
- **TODO/FIXME/HACK**: unresolved markers with surrounding context
- **Type issues**: obvious mismatches, missing hints on public APIs
- **Security**: hardcoded secrets, overly broad permissions, unsafe patterns
- **Dependency health**: unused packages in requirements.txt / package.json

## Rules

- Be thorough. Read every file. Use grep and find to be systematic.
- Do NOT modify any source files. This is read-only.
- Write your report to: {report_path}

## Report format

```
# Code Audit — {date}
## Target: `{target_name}`

### Summary
<2-3 sentence health overview>

### Critical
<issues that could cause bugs or security problems>

### Dead Code
<unused imports, unreachable functions, etc>

### Drift & Inconsistency
<patterns that diverge from the codebase norm>

### Duplication
<repeated logic that should be consolidated>

### Stale Config & Dependencies
<outdated or unused configuration>

### TODOs & Unfinished Work
<markers with file:line and context>

### Recommendations
<prioritized list of suggested improvements>
```

Every finding must include the file path and line number.
"""


# -- Dispatch --------------------------------------------------------------

def dispatch(*, provider, prompt, task, cwd, max_turns, timeout_sec):
    """Run a single audit session. Returns dict with output, exit_code, duration."""
    system_file = None

    if provider == "codex":
        cli = _find_cli("codex")
        combined = prompt + "\n\n---\n\n" + task
        cmd = [cli, "exec", "--full-auto", "-C", str(cwd)]
    else:
        cli = _find_cli("claude")
        combined = task
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=".md", delete=False, encoding="utf-8",
            ) as f:
                f.write(prompt)
                system_file = f.name
        except Exception:
            system_file = None
        cmd = [cli, "--print", "--max-turns", str(max_turns),
               "--dangerously-skip-permissions"]
        if system_file:
            cmd.extend(["--append-system-prompt-file", system_file])

    env = {k: v for k, v in os.environ.items()
           if k not in {"ANTHROPIC_API_KEY"}}
    env["PYTHONUTF8"] = "1"

    start = time.time()
    result = {}
    try:
        proc = subprocess.run(
            cmd, input=combined, capture_output=True, text=True,
            encoding="utf-8", errors="replace",
            cwd=str(cwd), env=env, timeout=timeout_sec)
        result["exit_code"] = proc.returncode
        result["output"] = proc.stdout
        if proc.returncode != 0:
            result["error"] = proc.stderr[:500] if proc.stderr else ""
    except subprocess.TimeoutExpired:
        result["exit_code"] = -1
        result["error"] = f"Timed out after {timeout_sec}s"
    except FileNotFoundError:
        result["exit_code"] = -1
        result["error"] = f"CLI not found: {cli}"
    except Exception as exc:
        result["exit_code"] = -1
        result["error"] = str(exc)
    finally:
        if system_file:
            try:
                Path(system_file).unlink(missing_ok=True)
            except Exception:
                pass

    result["duration_sec"] = round(time.time() - start, 1)
    return result


# -- Diff ------------------------------------------------------------------

def diff_reports(current_path, previous_path):
    """Compare two audit reports. Returns (added, removed, full_diff)."""
    curr = current_path.read_text(encoding="utf-8").splitlines(keepends=True)
    prev = previous_path.read_text(encoding="utf-8").splitlines(keepends=True)
    diff = list(difflib.unified_diff(prev, curr,
                                     fromfile=previous_path.name,
                                     tofile=current_path.name))
    added = [l for l in diff if l.startswith("+") and not l.startswith("+++")]
    removed = [l for l in diff if l.startswith("-") and not l.startswith("---")]
    return added, removed, diff


# -- Main ------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Autonomous code auditor")
    parser.add_argument("target", help="Path to the codebase to audit")
    parser.add_argument("--provider", default="claude",
                        choices=["codex", "claude"])
    parser.add_argument("--max-turns", type=int, default=50)
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--diff", action="store_true",
                        help="Just diff the last two audits and exit")
    args = parser.parse_args()

    target = Path(args.target).resolve()
    if not target.is_dir():
        print(f"  Error: {target} is not a directory")
        sys.exit(1)

    AUDITS_DIR.mkdir(parents=True, exist_ok=True)
    date = datetime.now().strftime("%Y-%m-%d")
    slug = target.name
    report_path = AUDITS_DIR / f"{slug}-{date}.md"

    # Find previous report
    previous = sorted(AUDITS_DIR.glob(f"{slug}-*.md"))
    previous = [p for p in previous if p != report_path]
    prev_path = previous[-1] if previous else None

    # --diff mode: just compare and exit
    if args.diff:
        if not prev_path:
            print("  No previous audits to diff.")
            sys.exit(1)
        if not report_path.exists():
            print(f"  No current audit for today. Run without --diff first.")
            sys.exit(1)
        added, removed, full = diff_reports(report_path, prev_path)
        print(f"\n  Diff: {prev_path.name} → {report_path.name}")
        print(f"  +{len(added)} new findings, -{len(removed)} resolved\n")
        for line in full:
            print(line, end="")
        return

    # Banner
    print("\n============================================")
    print("        C O D E   A U D I T O R")
    print("============================================")
    print(f"  Target:    {target}")
    print(f"  Provider:  {args.provider}")
    print(f"  Turns:     {args.max_turns}")
    print(f"  Timeout:   {args.timeout}s")
    print(f"  Report:    {report_path}")
    if prev_path:
        print(f"  Previous:  {prev_path.name}")
    print()

    # Build prompt
    prompt = AUDITOR.format(
        report_path=report_path,
        date=date,
        target_name=slug,
    )

    task = f"Audit the codebase at: {target}\nWrite the report to: {report_path}"
    if prev_path and prev_path.exists():
        task += (f"\n\nA previous audit exists at {prev_path}. "
                 "Read it first and note what changed or was fixed since then.")

    # Run
    print("  Scanning...")
    t0 = time.time()
    result = dispatch(provider=args.provider, prompt=prompt, task=task,
                      cwd=target, max_turns=args.max_turns,
                      timeout_sec=args.timeout)
    elapsed = round(time.time() - t0)

    # Report
    if report_path.exists():
        report = report_path.read_text(encoding="utf-8")
        findings = len(re.findall(r"^[-*] ", report, re.MULTILINE))
        print(f"\n  [DONE] Audit complete  ({elapsed}s)")
        print(f"    Report:   {report_path}")
        print(f"    Findings: ~{findings} items")
        if prev_path and prev_path.exists():
            added, removed, _ = diff_reports(report_path, prev_path)
            if added or removed:
                print(f"    Delta:    +{len(added)} new, "
                      f"-{len(removed)} resolved since {prev_path.name}")
    else:
        print(f"\n  [WARN] No report file written  ({elapsed}s)")
        if result.get("error"):
            print(f"    Error: {result['error']}")
        # Try extracting from stdout
        output = result.get("output", "")
        m = re.search(r"(^# Code Audit.+)", output, re.MULTILINE | re.DOTALL)
        if m:
            report_path.write_text(m.group(1).strip(), encoding="utf-8")
            print(f"    Extracted report from output → {report_path}")


if __name__ == "__main__":
    main()
