# Code Auditor

Autonomous codebase maintenance scanner. Point it at a repo, get a structured
report of dead code, drift, duplication, stale config, and security issues.

## Usage

```
python run.py /path/to/repo
```

That's it. One file, no dependencies beyond Python 3.10+ and a Claude or Codex CLI.

## Options

```
python run.py /path/to/repo                  # scan with claude (default)
python run.py /path/to/repo --provider codex # scan with codex
python run.py /path/to/repo --max-turns 80   # more thorough scan
python run.py /path/to/repo --diff           # diff against previous audit
```

## How it works

1. Launches a Claude (or Codex) session pointed at your codebase
2. Agent reads every file, greps for patterns, builds a findings list
3. Writes a structured markdown report to `audits/<repo>-<date>.md`
4. On subsequent runs, diffs against the previous audit to show what changed

## Reports

Reports land in `audits/` (gitignored by default). Each report follows a
fixed structure: Summary, Critical, Dead Code, Drift, Duplication,
Stale Config, TODOs, Recommendations. Every finding includes file path
and line number.

## Requirements

- Python 3.10+
- [Claude Code CLI](https://docs.anthropic.com/en/docs/claude-code) or
  [Codex CLI](https://github.com/openai/codex) on your PATH
