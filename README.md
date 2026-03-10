# Code Auditor

Autonomous codebase maintenance scanner. Point it at a repo, get a structured
report of dead code, drift, duplication, stale config, and security issues.

## Usage

```
python run.py /path/to/repo
```

That's it. One file, no dependencies beyond Python 3.10+ and a Claude or Codex CLI.

## How it works

1. **Discovery** — walks the target directory, identifies top-level folders
2. **Scan** — launches one Claude/Codex session per folder, each writes a partial report
3. **Merge** — final session reads all partials and produces a unified report
4. **Diff** — on subsequent runs, compares against the previous audit

```
  Chunks: 5 (root-files, core, ml_swarm, research, scripts)

  [1/5] Scanning root-files/ ...
         142.3s  [ok]
  [2/5] Scanning core/ ...
         98.7s  [ok]
  ...

  Merging 5 partials...

  [DONE] Audit complete  (583s)
    Report:   audits/myrepo-2026-03-10.md
    Partials: 5
    Findings: ~47 items
```

## Options

```
python run.py /path/to/repo                    # scan with claude (default)
python run.py /path/to/repo --provider codex   # scan with codex
python run.py /path/to/repo --max-turns 50     # more turns per chunk
python run.py /path/to/repo --timeout 1200     # longer timeout per session
python run.py /path/to/repo --diff             # diff against previous audit
```

## Reports

Reports land in `audits/` (gitignored by default). Each report follows a
fixed structure: Summary, Critical, Dead Code, Drift, Duplication,
Stale Config, TODOs, Recommendations. Every finding includes file path
and line number.

Partial reports (one per scanned directory) are kept in `audits/partials/`.

## Scheduling

The script runs headlessly with no interactive prompts, so it works with
any scheduler:

```bash
# cron (nightly at 2am)
0 2 * * * cd /path/to/auditor && python run.py /path/to/repo

# Windows Task Scheduler
schtasks /create /tn "CodeAudit" /tr "python D:\auditor\run.py D:\myrepo" /sc daily /st 02:00
```

Each run produces a dated report. Use `--diff` the next morning to see
what changed since the last audit.

## Requirements

- Python 3.10+
- [Claude Code CLI](https://docs.anthropic.com/en/docs/claude-code) or
  [Codex CLI](https://github.com/openai/codex) on your PATH
