#!/usr/bin/env bash
# two-seat-review.sh — dispatch one brief to two AI CLIs in parallel and
# collect one verdict file per seat. Integration and the final judgement
# stay with the human; this script never merges or votes on the answers.
#
# Usage:
#   two-seat-review.sh <brief-file> <output-dir> [--workdir <dir>]
#
# Legs are a small explicit list (see LEGS below and run_leg). The defaults
# are "claude" (Claude Code CLI) and "codex" (Codex CLI). To add a third
# seat, add its name to LEGS and one case branch in run_leg — there is
# deliberately no plugin system.
#
# Environment overrides:
#   CLAUDE_BIN              claude binary        (default: claude)
#   CODEX_BIN               codex binary         (default: codex)
#   CLAUDE_MODEL            passed as claude --model when set
#   CODEX_MODEL             passed as codex exec --model when set
#   CODEX_EFFORT            passed as codex -c model_reasoning_effort=<v> when set
#   CLAUDE_TOOLS            built-in tools the claude seat may use, passed
#                           as claude --tools (default: "Read,Grep,Glob" —
#                           read-only file tools only). Widening this (e.g.
#                           adding Bash) lets the seat run tests but ends
#                           the read-only guarantee; see README.
#   LEG_TIMEOUT             per-leg timeout in seconds (default: 1200)
#   VOTE_MARKER             marker a verdict must contain (default: "Vote:")
#
# Non-idempotent: if the output directory already contains verdict files or
# a run.log, the script refuses to run. Reviews run once; use a fresh
# output directory for a re-run.
#
# Read-only posture: the codex seat runs with `-s read-only` (a sandbox
# enforced by the CLI) and `--ignore-user-config` (no user config.toml is
# loaded; authentication still comes from CODEX_HOME). The claude seat
# runs with `--safe-mode` (CLAUDE.md, skills, plugins, hooks, MCP servers
# and other customizations disabled), `--strict-mcp-config` (no MCP
# servers beyond an explicit --mcp-config, of which this script passes
# none) and `--tools "$CLAUDE_TOOLS"` (an allowlist of built-in tools;
# the default is read-only file tools only — no Bash, no Edit/Write).
# Both seats run in a fresh neutral temporary directory unless --workdir
# is given, so they do not pick up project context by accident. Note that
# read-only is not read-isolation: a seat can still READ any file its
# tools can reach. See "What the seats can see" in README.md.
set -uo pipefail

# ---------------------------------------------------------------- legs ---
# name | verdict file (inside the output dir)
LEGS=(
  "claude|verdict-claude.md"
  "codex|verdict-codex.md"
)

brief=${1:-}
outdir=${2:-}
workdir_opt=""
if [ "${3:-}" = "--workdir" ] && [ -n "${4:-}" ]; then
  workdir_opt=$4
elif [ -n "${3:-}" ]; then
  echo "usage: $0 <brief-file> <output-dir> [--workdir <dir>]" >&2
  exit 2
fi
if [ -z "$brief" ] || [ -z "$outdir" ]; then
  echo "usage: $0 <brief-file> <output-dir> [--workdir <dir>]" >&2
  exit 2
fi
[ -f "$brief" ] || { echo "brief not found: $brief" >&2; exit 2; }
[ -s "$brief" ] || { echo "brief is empty: $brief" >&2; exit 2; }

claude_bin=${CLAUDE_BIN:-claude}
codex_bin=${CODEX_BIN:-codex}
claude_model=${CLAUDE_MODEL:-}
codex_model=${CODEX_MODEL:-}
codex_effort=${CODEX_EFFORT:-}
claude_tools=${CLAUDE_TOOLS:-Read,Grep,Glob}
leg_timeout=${LEG_TIMEOUT:-1200}
vote_marker=${VOTE_MARKER:-Vote:}

# Validate the timeout before launching anything: a non-numeric value
# would silently disable the timeout branch in run_seat.
case "$leg_timeout" in
  ''|*[!0-9]*)
    echo "LEG_TIMEOUT must be a positive integer (seconds), got: '$leg_timeout'" >&2
    exit 2
    ;;
esac
if [ "$leg_timeout" -lt 1 ]; then
  echo "LEG_TIMEOUT must be a positive integer (seconds), got: '$leg_timeout'" >&2
  exit 2
fi

for bin in "$claude_bin" "$codex_bin"; do
  if ! command -v "$bin" >/dev/null 2>&1 && [ ! -x "$bin" ]; then
    echo "required CLI not found or not executable: $bin" >&2
    exit 2
  fi
done

brief_abs=$(cd "$(dirname "$brief")" && pwd)/$(basename "$brief")
brief_sha=$(sha256sum "$brief_abs" | cut -d' ' -f1)

# --- non-idempotent guard: never overwrite an earlier review ---
if [ -d "$outdir" ]; then
  shopt -s nullglob
  existing=("$outdir"/verdict-*.md)
  shopt -u nullglob
  # run.log is a plain path, not a glob: nullglob never drops it, so it
  # has to be tested for explicitly. Listing it unconditionally would
  # refuse every existing directory, even an empty one.
  [ -e "$outdir/run.log" ] && existing+=("$outdir/run.log")
  if [ "${#existing[@]}" -gt 0 ]; then
    echo "REFUSING: output directory already contains review files:" >&2
    printf '  %s\n' "${existing[@]}" >&2
    echo "Reviews run once. Use a fresh output directory for a re-run." >&2
    exit 3
  fi
fi
# Check --workdir before creating anything, so a mistyped path does not
# leave an output directory behind.
if [ -n "$workdir_opt" ] && [ ! -d "$workdir_opt" ]; then
  echo "workdir not found: $workdir_opt" >&2
  exit 2
fi
mkdir -p "$outdir" || { echo "cannot create output dir: $outdir" >&2; exit 2; }
outdir_abs=$(cd "$outdir" && pwd)
runlog="$outdir_abs/run.log"

# --- neutral working directory for the seats ---
neutral_dir=""
if [ -n "$workdir_opt" ]; then
  run_cwd=$(cd "$workdir_opt" && pwd)
else
  neutral_dir=$(mktemp -d)
  run_cwd=$neutral_dir
fi

timedir=$(mktemp -d)
cleanup() {
  [ -n "$neutral_dir" ] && rm -rf "$neutral_dir"
  rm -rf "$timedir"
}

# Kill any legs still running on interrupt. Each leg runs in a subshell
# that traps TERM/INT itself and kills its seat's process group; the main
# trap forwards the signal to the leg subshells listed in leg_pids.
leg_pids=()
on_interrupt() {
  echo "interrupted — killing running legs" >&2
  for p in "${leg_pids[@]}"; do
    kill -TERM "$p" 2>/dev/null
  done
  sleep 2
  for p in "${leg_pids[@]}"; do
    kill -KILL "$p" 2>/dev/null
  done
  cleanup
  exit 130
}
trap on_interrupt INT TERM

cli_version() {
  local v
  v=$(timeout 10 "$1" --version </dev/null 2>/dev/null | head -1)
  [ -n "$v" ] && echo "$v" || echo "unknown"
}
claude_ver=$(cli_version "$claude_bin")
codex_ver=$(cli_version "$codex_bin")

{
  echo "two-seat-review run"
  echo "started_utc: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "brief: $brief_abs"
  echo "brief_sha256: $brief_sha"
  echo "vote_marker: $vote_marker"
  echo "leg_timeout_sec: $leg_timeout"
  echo "workdir: $run_cwd"
  echo "claude_bin: $claude_bin"
  echo "claude_version: $claude_ver"
  echo "claude_model: ${claude_model:-(cli default)}"
  echo "claude_tools: $claude_tools"
  echo "codex_bin: $codex_bin"
  echo "codex_version: $codex_ver"
  echo "codex_model: ${codex_model:-(cli default)}"
  echo "codex_effort: ${codex_effort:-(cli default)}"
} > "$runlog"

size_of() { [ -f "$1" ] && stat -c%s "$1" || echo 0; }

# Run one command (the seat) in its own session/process group from the
# neutral cwd, with the brief on stdin, enforcing the per-leg timeout.
# Partial output is preserved: stdout/stderr go straight to files.
# Writes the exit code (124 on timeout) to $timedir/rc-<name>.
SEAT_PID=""
run_seat() {
  local name=$1 outfile=$2 errfile=$3
  shift 3
  local start end rc pid elapsed
  start=$(date +%s)
  cd "$run_cwd" || { echo "99" > "$timedir/rc-$name"; echo 0 > "$timedir/dur-$name"; return; }
  # setsid puts the seat in its own process group (pid == group id), so a
  # timeout or interrupt can kill the seat together with its children.
  setsid "$@" < "$brief_abs" > "$outfile" 2> "$errfile" &
  pid=$!
  SEAT_PID=$pid
  elapsed=0
  rc=0
  while kill -0 "$pid" 2>/dev/null; do
    if [ "$elapsed" -ge "$leg_timeout" ]; then
      kill -TERM -- "-$pid" 2>/dev/null
      sleep 3
      kill -KILL -- "-$pid" 2>/dev/null
      rc=124
      break
    fi
    sleep 1
    elapsed=$((elapsed + 1))
  done
  if [ "$rc" -ne 124 ]; then
    wait "$pid" || rc=$?
  else
    wait "$pid" 2>/dev/null
  fi
  SEAT_PID=""
  end=$(date +%s)
  echo "$rc" > "$timedir/rc-$name"
  echo $((end - start)) > "$timedir/dur-$name"
}

# One case branch per seat. To add a seat: add a name to LEGS above and a
# branch here that calls run_seat with the seat's command.
run_leg() {
  local name=$1 outfile=$2
  local errfile="$outfile.stderr.log"
  # Forwarded interrupt: kill this leg's seat process group, then exit.
  trap 'if [ -n "$SEAT_PID" ]; then kill -TERM -- "-$SEAT_PID" 2>/dev/null; sleep 1; kill -KILL -- "-$SEAT_PID" 2>/dev/null; fi; exit 130' INT TERM
  case "$name" in
    claude)
      # --safe-mode disables user/project customization (CLAUDE.md,
      # skills, plugins, hooks, MCP servers); --strict-mcp-config keeps
      # every MCP server out (no --mcp-config is passed); --tools is an
      # allowlist, so only the named built-in tools exist for the seat.
      local args=(-p --safe-mode --strict-mcp-config --tools "$claude_tools")
      [ -n "$claude_model" ] && args+=(--model "$claude_model")
      # claude prints its answer on stdout, which run_seat sends to the
      # verdict file.
      run_seat "$name" "$outfile" "$errfile" "$claude_bin" "${args[@]}"
      ;;
    codex)
      local args=(exec -s read-only --ignore-user-config
                  --skip-git-repo-check --ephemeral
                  -o "$outfile")
      [ -n "$codex_model" ] && args+=(-m "$codex_model")
      [ -n "$codex_effort" ] && args+=(-c "model_reasoning_effort=\"$codex_effort\"")
      # codex writes its final message to the verdict file via -o; its
      # stdout is chatter, kept separately as a .stdout.log.
      run_seat "$name" "$outfile.stdout.log" "$errfile" "$codex_bin" "${args[@]}"
      ;;
    *)
      echo "unknown leg: $name" >&2
      echo "2" > "$timedir/rc-$name"
      echo "0" > "$timedir/dur-$name"
      ;;
  esac
}

# --- dispatch all legs in parallel ---
echo "dispatching brief to ${#LEGS[@]} seats (parallel)..."
t0=$(date +%s)
leg_pids=()
for spec in "${LEGS[@]}"; do
  leg_name=${spec%%|*}
  leg_file=${spec#*|}
  run_leg "$leg_name" "$outdir_abs/$leg_file" &
  leg_pids+=($!)
done
for p in "${leg_pids[@]}"; do wait "$p"; done
t1=$(date +%s)
trap - INT TERM

# --- verdict checks: exit code alone is never success ---
fail=0
{
  echo "finished_utc: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
} >> "$runlog"
echo "--- verdict summary ---"
for spec in "${LEGS[@]}"; do
  leg_name=${spec%%|*}
  leg_file=${spec#*|}
  vf="$outdir_abs/$leg_file"
  rc=$(cat "$timedir/rc-$leg_name" 2>/dev/null || echo "?")
  dur=$(cat "$timedir/dur-$leg_name" 2>/dev/null || echo "?")
  bytes=$(size_of "$vf")
  status=""
  if [ "$rc" = "124" ]; then
    status="TIMEOUT"
    fail=1
  elif [ "$rc" != "0" ]; then
    status="FAILED(exit=$rc)"
    fail=1
  fi
  if [ ! -f "$vf" ]; then
    status="$status MISSING"
    fail=1
  elif [ "$bytes" -eq 0 ]; then
    status="$status EMPTY"
    fail=1
  elif ! awk -v m="$vote_marker" 'index($0, m) == 1 { f=1; exit } END { exit(f ? 0 : 1) }' "$vf"; then
    # Line-anchored, literal match — same rule as check_votes.py: the
    # marker only counts at the start of a line, not mid-line or quoted.
    status="$status NO_MARKER"
    fail=1
  fi
  status=${status# }
  [ -z "$status" ] && status="OK"
  printf '%-7s %-22s %7s bytes  %ss  %s\n' "$leg_name" "$status" "$bytes" "$dur" "$vf"
  echo "$leg_name: exit=$rc status=$status bytes=$bytes duration_sec=$dur file=$vf" >> "$runlog"
done
echo "run log: $runlog"
echo "total wall: $((t1 - t0))s"
cleanup

if [ "$fail" -ne 0 ]; then
  echo "one or more seats failed, timed out, or produced no valid verdict" >&2
  exit 1
fi
exit 0
