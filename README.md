# two-seat-review

Dispatch one review brief to two AI CLIs — Claude Code and Codex — in
parallel, and collect one verdict file per seat.

You write a brief (verified facts, explicit questions, an intent line
per question). The runner sends the same brief to both CLIs at once,
each in a read-only posture from a neutral working directory, and
collects `verdict-claude.md` and `verdict-codex.md`. A verdict only
counts as collected if the file exists, is non-empty, and carries the
vote marker (`Vote:` by default).

## What it is not

- **No auto-integration.** The script never merges the verdicts, never
  counts votes, and never decides. Integration — reading both verdicts,
  weighing them, and making the final call — stays with the human.
  That separation is the design, not a missing feature.
- **No credentials handling.** Both CLIs must already be installed and
  authenticated by you. The kit never reads, stores, or passes tokens.
- **Not a plugin platform.** The seats are a small explicit list in the
  script. Adding a third seat means editing that list (see below).

## Requirements

- Linux with GNU coreutils and util-linux: the script uses `timeout`,
  `setsid` (util-linux), GNU `stat -c`, `sha256sum`, and `mktemp`.
- bash 4.4 or later.
- Python 3, for `check_votes.py`.
- The Claude Code CLI (`claude`) and the Codex CLI (`codex`) on your
  PATH, each authenticated with your own account.
- Tested on Linux only. macOS is **not** just unverified: it needs GNU
  coreutils / util-linux equivalents (or adjustments to the commands
  above) and a newer bash — the stock bash 3.2 can fail on this script.
  Windows is unverified.

**Cost note: one run consumes usage quota from BOTH of your CLI
subscriptions** (one full model call per seat, on a long brief possibly
a long one). There are no retries — a failed seat fails loudly and you
decide whether to re-run.

## Usage

```sh
cp brief-template.md my-brief.md   # then fill it in
./two-seat-review.sh my-brief.md runs/2026-01-01-topic/
```

Output directory contents:

- `verdict-claude.md`, `verdict-codex.md` — the verdicts
  (plus `.stderr.log` per seat; the codex seat's chatter goes to
  `verdict-codex.md.stdout.log`, its final message to the verdict file)
- `run.log` — brief SHA-256, CLI versions, model/effort used, and per-seat
  exit code, byte count, duration, and status

Exit codes: 0 = both verdicts collected and valid; 1 = at least one seat
failed, timed out, or produced no valid verdict; 2 = usage/setup error;
3 = refused (output directory already contains a review).

Runs are **non-idempotent on purpose**: if the output directory already
contains verdict files or a `run.log`, the script refuses to run.
Reviews run once; use a fresh output directory for a re-run. An existing
directory without those files (an empty one, for example) is accepted.

Verify a set of verdicts any time with:

```sh
python3 check_votes.py --dir runs/2026-01-01-topic/
```

The default check is strict: a verdict counts only if a line *starts*
with the vote marker. `check_votes.py --form long` exists for older
long-form verdicts that were never asked to use the marker — treat it
as a weak check: its conclusion words (e.g. `Approve`, `可`) match
ordinary sentences, so it can pass a file that decided nothing.

## How the seats are run

- **Claude seat:** `claude -p --safe-mode --strict-mcp-config --tools
  "Read,Grep,Glob"` with the brief on stdin. `--safe-mode` disables
  CLAUDE.md, skills, plugins, hooks, MCP servers, and other
  customizations; `--strict-mcp-config` keeps every MCP server out (the
  script passes no `--mcp-config`); `--tools` is an allowlist, so by
  default the seat has only the read-only file tools — no Bash, no
  Edit/Write.
- **Codex seat:** `codex exec -s read-only --ignore-user-config
  --skip-git-repo-check --ephemeral`, brief on stdin, final message
  captured with `-o verdict-codex.md`. `-s read-only` is a sandbox
  enforced by the CLI; `--ignore-user-config` keeps your
  `$CODEX_HOME/config.toml` (settings, MCP servers, hooks) out of the
  run — authentication still comes from `CODEX_HOME`.
- Both seats run from a fresh neutral temporary directory, so they do
  not silently pick up your project's `CLAUDE.md` / `AGENTS.md` or your
  current directory's files. If a review genuinely needs project
  context, say so in the brief and pass `--workdir <dir>` — know that
  the seats will then read whatever context files live there.
- Per-leg timeout (default 1200 s): on timeout the seat's whole process
  group is killed; whatever partial output was written stays on disk
  and the seat is reported as `TIMEOUT`. No automatic retries.
- Success is never the exit code alone. After the run, each verdict
  file must exist, be non-empty, and contain the vote marker; the
  summary distinguishes `FAILED(exit=N)`, `EMPTY`, `MISSING`,
  `NO_MARKER`, and `TIMEOUT`.

## Read-only posture — and what it does not do

The two seats are read-only by different mechanisms:

- **Codex:** the `-s read-only` sandbox is enforced by the CLI; the
  seat's commands cannot write.
- **Claude:** the guarantee is the `--tools` allowlist (`CLAUDE_TOOLS`,
  default `Read,Grep,Glob`) plus `--safe-mode`. Only the named built-in
  tools exist for the seat, and the defaults are read-only file tools.

You can widen the Claude seat — e.g.
`CLAUDE_TOOLS="Read,Grep,Glob,Bash"` lets it run the test suite it is
reviewing. Be plain about the trade-off: **the moment Bash (or
Edit/Write) is in the list, the read-only guarantee is gone** — a seat
with Bash can write and delete files, bounded only by the OS user it
runs as.

### What the seats can see

Read-only means "cannot write"; it does **not** mean "cannot read".

- Both seats can read any file their tools can reach — the Codex
  sandbox allows reading the disk, and the Claude allowlist still
  reads files via Read/Grep/Glob. A brief that (accidentally or
  maliciously) points a seat at a secrets file can make the seat read
  it.
- The neutral working directory only prevents picking up project
  context (a project's `CLAUDE.md` / `AGENTS.md`) **by accident**. It
  is not access isolation.
- The brief — and any file a seat reads — is sent to the respective
  model provider (Anthropic for the Claude seat, OpenAI for the Codex
  seat) as part of the model call.
- Verdict files are saved **verbatim**. If a seat read a secret, it
  could write that secret into its verdict. Check verdicts before
  sharing a run directory — and note that `run.log` contains absolute
  paths (your brief's location, your home directory name).

If a brief is not fully trusted, run the kit in an environment where
only the material meant for review is readable.

## Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `CLAUDE_BIN` | `claude` | Claude Code binary |
| `CODEX_BIN` | `codex` | Codex binary |
| `CLAUDE_MODEL` | (CLI default) | passed as `claude --model` |
| `CODEX_MODEL` | (CLI default) | passed as `codex exec --model` |
| `CODEX_EFFORT` | (CLI default) | passed as codex `model_reasoning_effort` |
| `CLAUDE_TOOLS` | `Read,Grep,Glob` | built-in tools the claude seat may use (`--tools` allowlist). Adding `Bash` lets the seat run tests but ends the read-only guarantee — see "Read-only posture" |
| `LEG_TIMEOUT` | `1200` | per-leg timeout, seconds |
| `VOTE_MARKER` | `Vote:` | marker a verdict must contain |

## Writing a brief

The quality of the review is decided by the brief. `brief-template.md`
(English) and `brief-template.ja.md` (Japanese) encode the rules:

- Background is **verified facts only**, each with a source. No guesses,
  no interpretation.
- **No prior verdicts in the brief.** A reviewer who sees another seat's
  conclusion first is no longer an independent seat.
- One **intent line** per question: what it decides, what counts as
  success.
- An **identifiers** section that points unambiguously at the thing
  under review (commit SHA, paths, artefact IDs).
- An honest **not-yet-verified** list.
- An answer format that requires a `Vote:` line per question, so
  collection can be checked mechanically (`check_votes.py`).

## Adding a third seat

1. Add a line to the `LEGS` list at the top of `two-seat-review.sh`
   (`"name|verdict-name.md"`).
2. Add one `case` branch for it in `run_leg` that calls `run_seat` with
   the CLI's command, keeping the read-only posture and the
   final-message-to-file pattern.

That is all — the timeout, marker check, summary, and run.log handle
any number of seats. (The name of this kit stays "two-seat" because two
independent seats plus a human integrator is the configuration it was
built and tested with.)

## Example

`examples/` contains a real two-seat review — brief and both
verdicts — from a pre-publication review of two small packages. It was
conducted manually **before this kit's template rules existed**, so it
predates the intent-line and `Vote:`-marker requirements; see
`examples/README.md` for the details.

## Scope and unverified areas

- Verified by the author on Linux (bash 5.2, Python 3.12) with Claude
  Code 2.1.332 and Codex CLI 0.164.0-alpha.9: a full two-seat run under
  the default posture described above; refusal on re-run; marker
  checking, including a verdict whose marker appears only mid-line
  failing.
- Independence from user settings: the Claude seat runs with
  `--safe-mode` and the Codex seat with `--ignore-user-config`, so
  neither seat loads your user or project customization (CLAUDE.md,
  skills, plugins, hooks, MCP servers, `config.toml`). The one
  dependency that remains is authentication, which lives under each
  CLI's own home directory — that is the CLI's own store, and this kit
  cannot isolate it.
- Unverified: macOS/Windows (see Requirements — macOS needs GNU tools
  and adjustments, not just testing), other CLI versions, briefs that
  require the seats to inspect a large codebase (the neutral-directory
  default works against that; use `--workdir` and expect longer runs),
  and any CLI behaviour changes after the versions above.

## Tests

`tests/` exercises the runner and `check_votes.py` with stub CLIs (set
through `CLAUDE_BIN` / `CODEX_BIN`), so no model is called and no quota
is used:

```sh
python3 -m unittest discover -s tests -v
```

The stubs only prove the runner's own behaviour — argument passing, the
run-once guard, timeout handling, and the verdict checks. They say
nothing about how the real CLIs behave; that part is covered only by the
manual run listed under "Scope and unverified areas".

## License

MIT — see `LICENSE`.

---

## 日本語の概要

レビューのブリーフを Claude Code と Codex の2つの AI CLI に並行して送り、
席ごとに verdict ファイルを回収する小さなランナーです。

- 統合や最終判断は自動化しません。両方の票を読んで決めるのは人間の役目で、
  そこが設計の要点です。多数決ツールではありません。
- 両席とも読み取り専用の姿勢（Codex は `-s read-only` サンドボックスで
  強制、Claude は `--safe-mode` と読み取り専用ツールの許可リスト）で、
  中立な作業ディレクトリから実行します。ただし読み取り専用は「読めない」
  ことではなく、席は到達できるファイルを読めます（本文の "What the seats
  can see" を参照）。
- 票は「ファイルが存在し、空でなく、`Vote:` マーカーを含む」ときだけ
  回収できたものとして扱います。終了コードだけでは成功にしません。
- 実行は冪等ではありません。出力先に既存の票があれば起動を拒否します。
- **1回の実行で両 CLI の利用枠を消費します。** 認証は各 CLI 側のものを
  使うだけで、このキットが資格情報に触れることはありません。
- ブリーフの書き方（検証済みの事実だけ、先行する票を入れない、問いごとに
  意図を1行）は `brief-template.ja.md` にあります。実例一式は `examples/` に同梱しています。
