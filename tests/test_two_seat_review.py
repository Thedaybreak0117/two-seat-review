"""Tests for two-seat-review.sh and check_votes.py.

No model is called and nothing leaves the machine: the two CLIs are
replaced by small stub scripts through CLAUDE_BIN / CODEX_BIN. The stubs
record what they were given and behave as the STUB_*_MODE variables say.

Run from the repository root:

    python3 -m unittest discover -s tests -v
"""
import hashlib
import importlib.util
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNNER = ROOT / "two-seat-review.sh"
CHECK_VOTES = ROOT / "check_votes.py"

STUB_CLAUDE = r"""#!/usr/bin/env bash
# Test stub for the claude CLI: no network, no model call.
if [ "${1:-}" = "--version" ]; then echo "stub-claude 0.0.0"; exit 0; fi
printf '%s\n' "$@" > "$STUB_LOG_DIR/claude.args"
pwd > "$STUB_LOG_DIR/claude.cwd"
cat > "$STUB_LOG_DIR/claude.stdin"
case "${STUB_CLAUDE_MODE:-ok}" in
  ok)      printf 'Vote: Q1 Approve\nreason line\n' ;;
  midline) printf 'My Vote: Q1 Approve\n' ;;
  custom)  printf 'Decision: Q1 Approve\n' ;;
  empty)   : ;;
  fail)    printf 'Vote: Q1 Approve\n'; exit 7 ;;
  sleep)   sleep 60 ;;
esac
"""

STUB_CODEX = r"""#!/usr/bin/env bash
# Test stub for the codex CLI: no network, no model call.
if [ "${1:-}" = "--version" ]; then echo "stub-codex 0.0.0"; exit 0; fi
printf '%s\n' "$@" > "$STUB_LOG_DIR/codex.args"
pwd > "$STUB_LOG_DIR/codex.cwd"
out=""
while [ $# -gt 0 ]; do
  if [ "$1" = "-o" ]; then out=${2:-}; shift; fi
  shift
done
cat > "$STUB_LOG_DIR/codex.stdin"
echo "stub chatter on stdout"
case "${STUB_CODEX_MODE:-ok}" in
  ok)      printf 'Vote: Q1 Reject\nreason line\n' > "$out" ;;
  custom)  printf 'Decision: Q1 Reject\n' > "$out" ;;
  missing) : ;;
esac
"""

BRIEF_TEXT = "# Review brief: synthetic\n\nQ1. Is the sample acceptable?\n"


def _write_executable(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


@unittest.skipUnless(
    sys.platform.startswith("linux") and shutil.which("bash") and shutil.which("setsid"),
    "the runner needs Linux with bash and util-linux (see README, Requirements)",
)
class RunnerTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        self.logs = self.tmp / "stub-logs"
        self.logs.mkdir()
        _write_executable(self.bin / "claude-stub", STUB_CLAUDE)
        _write_executable(self.bin / "codex-stub", STUB_CODEX)
        self.brief = self.tmp / "brief.md"
        self.brief.write_text(BRIEF_TEXT, encoding="utf-8")
        self.cwd = self.tmp / "caller-cwd"
        self.cwd.mkdir()
        self.out = self.tmp / "runs" / "review-1"

    def run_runner(self, *args, **env_overrides):
        """Run the runner; with no positional args, use the brief and out dir."""
        if not args:
            args = (str(self.brief), str(self.out))
        return self.run_raw(list(args), **env_overrides)

    def run_raw(self, args, **env_overrides):
        env = dict(os.environ)
        for name in ("CLAUDE_MODEL", "CODEX_MODEL", "CODEX_EFFORT", "CLAUDE_TOOLS",
                     "LEG_TIMEOUT", "VOTE_MARKER"):
            env.pop(name, None)
        env.update({
            "CLAUDE_BIN": str(self.bin / "claude-stub"),
            "CODEX_BIN": str(self.bin / "codex-stub"),
            "STUB_LOG_DIR": str(self.logs),
        })
        env.update(env_overrides)
        return subprocess.run(
            ["bash", str(RUNNER), *args],
            cwd=self.cwd, env=env, capture_output=True, text=True, timeout=120,
        )

    def stub_args(self, seat):
        return (self.logs / f"{seat}.args").read_text(encoding="utf-8").splitlines()

    # --- the normal run -------------------------------------------------

    def test_both_seats_collected(self):
        r = self.run_runner()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((self.out / "verdict-claude.md").read_text(encoding="utf-8"),
                         "Vote: Q1 Approve\nreason line\n")
        self.assertEqual((self.out / "verdict-codex.md").read_text(encoding="utf-8"),
                         "Vote: Q1 Reject\nreason line\n")
        # codex chatter is kept apart from the verdict
        self.assertIn("stub chatter",
                      (self.out / "verdict-codex.md.stdout.log").read_text(encoding="utf-8"))
        # both seats got the same brief on stdin
        for seat in ("claude", "codex"):
            self.assertEqual((self.logs / f"{seat}.stdin").read_text(encoding="utf-8"),
                             BRIEF_TEXT)
        log = (self.out / "run.log").read_text(encoding="utf-8")
        sha = hashlib.sha256(BRIEF_TEXT.encode("utf-8")).hexdigest()
        self.assertIn(f"brief_sha256: {sha}", log)
        self.assertIn("claude_version: stub-claude 0.0.0", log)
        self.assertIn("codex_version: stub-codex 0.0.0", log)
        self.assertRegex(log, r"(?m)^claude: exit=0 status=OK bytes=29 ")
        self.assertRegex(log, r"(?m)^codex: exit=0 status=OK bytes=28 ")

    def test_read_only_posture_flags_are_passed(self):
        r = self.run_runner()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        claude = self.stub_args("claude")
        self.assertEqual(claude, ["-p", "--safe-mode", "--strict-mcp-config",
                                  "--tools", "Read,Grep,Glob"])
        codex = self.stub_args("codex")
        self.assertEqual(codex[:6], ["exec", "-s", "read-only", "--ignore-user-config",
                                     "--skip-git-repo-check", "--ephemeral"])
        self.assertEqual(codex[6:], ["-o", str(self.out / "verdict-codex.md")])

    def test_model_effort_and_tools_overrides(self):
        r = self.run_runner(CLAUDE_MODEL="model-a", CODEX_MODEL="model-b",
                            CODEX_EFFORT="high", CLAUDE_TOOLS="Read")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        claude = self.stub_args("claude")
        self.assertEqual(claude[claude.index("--tools") + 1], "Read")
        self.assertEqual(claude[claude.index("--model") + 1], "model-a")
        codex = self.stub_args("codex")
        self.assertEqual(codex[codex.index("-m") + 1], "model-b")
        self.assertEqual(codex[codex.index("-c") + 1], 'model_reasoning_effort="high"')

    def test_seats_run_in_a_neutral_directory_that_is_removed(self):
        r = self.run_runner()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for seat in ("claude", "codex"):
            seat_cwd = Path((self.logs / f"{seat}.cwd").read_text(encoding="utf-8").strip())
            self.assertNotEqual(seat_cwd, self.cwd.resolve())
            self.assertNotEqual(seat_cwd, ROOT)
            self.assertFalse(seat_cwd.exists(), "neutral directory must be cleaned up")

    def test_workdir_option_is_used(self):
        work = self.tmp / "project"
        work.mkdir()
        r = self.run_runner(str(self.brief), str(self.out), "--workdir", str(work))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for seat in ("claude", "codex"):
            seat_cwd = Path((self.logs / f"{seat}.cwd").read_text(encoding="utf-8").strip())
            self.assertEqual(seat_cwd, work.resolve())
        self.assertTrue(work.is_dir(), "--workdir is the caller's directory; never removed")

    # --- the run-once guard ---------------------------------------------

    def test_existing_empty_output_dir_is_accepted(self):
        # An empty directory holds no earlier review, so there is nothing
        # to protect: the run must go ahead.
        self.out.mkdir(parents=True)
        r = self.run_runner()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((self.out / "verdict-claude.md").is_file())

    def test_output_dir_with_unrelated_files_is_accepted(self):
        self.out.mkdir(parents=True)
        (self.out / "notes.txt").write_text("unrelated\n", encoding="utf-8")
        r = self.run_runner()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((self.out / "notes.txt").read_text(encoding="utf-8"), "unrelated\n")

    def test_refuses_when_a_verdict_exists(self):
        self.out.mkdir(parents=True)
        earlier = self.out / "verdict-claude.md"
        earlier.write_text("Vote: Q1 Approve (earlier run)\n", encoding="utf-8")
        r = self.run_runner()
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("REFUSING", r.stderr)
        self.assertIn(str(earlier), r.stderr)
        # only files that exist are listed
        self.assertNotIn("run.log", r.stderr)
        self.assertEqual(earlier.read_text(encoding="utf-8"),
                         "Vote: Q1 Approve (earlier run)\n")
        self.assertFalse((self.logs / "claude.args").exists(), "no seat may start")

    def test_refuses_when_a_run_log_exists(self):
        self.out.mkdir(parents=True)
        (self.out / "run.log").write_text("two-seat-review run\n", encoding="utf-8")
        r = self.run_runner()
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn(str(self.out / "run.log"), r.stderr)
        self.assertEqual((self.out / "run.log").read_text(encoding="utf-8"),
                         "two-seat-review run\n")

    def test_second_run_into_the_same_directory_is_refused(self):
        self.assertEqual(self.run_runner().returncode, 0)
        r = self.run_runner(STUB_CLAUDE_MODE="midline")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertEqual((self.out / "verdict-claude.md").read_text(encoding="utf-8"),
                         "Vote: Q1 Approve\nreason line\n")

    # --- setup errors leave nothing behind --------------------------------

    def test_bad_workdir_is_a_setup_error_and_leaves_no_output_dir(self):
        r = self.run_runner(str(self.brief), str(self.out),
                            "--workdir", str(self.tmp / "no-such-dir"))
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("workdir not found", r.stderr)
        self.assertFalse(self.out.exists(),
                         "a setup error must not leave an output directory behind")

    def test_bad_workdir_then_corrected_rerun_succeeds(self):
        work = self.tmp / "project"
        work.mkdir()
        first = self.run_runner(str(self.brief), str(self.out),
                                "--workdir", str(self.tmp / "typo"))
        self.assertEqual(first.returncode, 2)
        second = self.run_runner(str(self.brief), str(self.out), "--workdir", str(work))
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)

    def test_usage_errors(self):
        cases = [
            [],
            [str(self.brief)],
            [str(self.brief), str(self.out), "--workdir"],
            [str(self.brief), str(self.out), "unexpected"],
            [str(self.tmp / "missing-brief.md"), str(self.out)],
        ]
        for args in cases:
            with self.subTest(args=args):
                r = self.run_raw(args)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertFalse(self.out.exists())
                self.assertFalse((self.logs / "claude.args").exists())

    def test_empty_brief_is_rejected(self):
        self.brief.write_text("", encoding="utf-8")
        r = self.run_runner()
        self.assertEqual(r.returncode, 2)
        self.assertIn("brief is empty", r.stderr)
        self.assertFalse(self.out.exists())

    def test_invalid_timeout_is_rejected_before_anything_runs(self):
        for value in ("abc", "0", "12s", "-5"):
            with self.subTest(value=value):
                r = self.run_runner(LEG_TIMEOUT=value)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertIn("LEG_TIMEOUT", r.stderr)
                self.assertFalse(self.out.exists())
                self.assertFalse((self.logs / "claude.args").exists())

    def test_missing_cli_is_a_setup_error(self):
        r = self.run_runner(CODEX_BIN=str(self.bin / "not-installed"))
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("required CLI not found", r.stderr)
        self.assertFalse(self.out.exists())

    # --- a verdict is more than an exit code ------------------------------

    def test_marker_in_mid_line_is_not_collected(self):
        r = self.run_runner(STUB_CLAUDE_MODE="midline")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertRegex(r.stdout, r"(?m)^claude\s+NO_MARKER\b")
        self.assertRegex(r.stdout, r"(?m)^codex\s+OK\b")

    def test_empty_verdict_is_not_collected(self):
        r = self.run_runner(STUB_CLAUDE_MODE="empty")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertRegex(r.stdout, r"(?m)^claude\s+EMPTY\b")

    def test_missing_verdict_is_not_collected(self):
        r = self.run_runner(STUB_CODEX_MODE="missing")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertRegex(r.stdout, r"(?m)^codex\s+MISSING\b")
        self.assertRegex(r.stdout, r"(?m)^claude\s+OK\b")

    def test_nonzero_exit_fails_even_with_a_valid_looking_verdict(self):
        r = self.run_runner(STUB_CLAUDE_MODE="fail")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertRegex(r.stdout, r"(?m)^claude\s+FAILED\(exit=7\)")
        log = (self.out / "run.log").read_text(encoding="utf-8")
        self.assertRegex(log, r"(?m)^claude: exit=7 status=FAILED\(exit=7\) ")

    def test_timeout_kills_the_seat_and_is_reported(self):
        r = self.run_runner(STUB_CLAUDE_MODE="sleep", LEG_TIMEOUT="1")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertRegex(r.stdout, r"(?m)^claude\s+TIMEOUT EMPTY\b")
        self.assertRegex(r.stdout, r"(?m)^codex\s+OK\b")

    def test_custom_vote_marker(self):
        r = self.run_runner(STUB_CLAUDE_MODE="custom", STUB_CODEX_MODE="custom",
                            VOTE_MARKER="Decision:")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("vote_marker: Decision:",
                      (self.out / "run.log").read_text(encoding="utf-8"))


def _load_check_votes():
    spec = importlib.util.spec_from_file_location("check_votes", CHECK_VOTES)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class CheckVotesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = _load_check_votes()

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)

    def write(self, name, text):
        path = self.tmp / name
        path.write_text(text, encoding="utf-8")
        return path

    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(CHECK_VOTES), *args],
                              capture_output=True, text=True, timeout=60)

    def test_marker_at_line_start_is_collected(self):
        path = self.write("verdict-a.md", "preface\nVote: Q1 Approve\n")
        self.assertEqual(self.mod.check(path, "Vote:"), "OK")

    def test_marker_in_mid_line_or_quoted_is_not_collected(self):
        for text in ("My Vote: Approve\n", "> Vote: Approve\n", " Vote: Approve\n"):
            with self.subTest(text=text):
                path = self.write("verdict-a.md", text)
                self.assertEqual(self.mod.check(path, "Vote:"), "NO_MARKER")

    def test_missing_and_empty(self):
        self.assertEqual(self.mod.check(self.tmp / "verdict-none.md", "Vote:"), "MISSING")
        self.assertEqual(self.mod.check(self.write("verdict-a.md", ""), "Vote:"), "EMPTY")

    def test_marker_is_matched_literally(self):
        path = self.write("verdict-a.md", "VoteX Approve\n")
        self.assertEqual(self.mod.check(path, "Vote."), "NO_MARKER")
        path = self.write("verdict-b.md", "Vote. Approve\n")
        self.assertEqual(self.mod.check(path, "Vote."), "OK")

    def test_long_form_is_the_weaker_check(self):
        path = self.write("verdict-a.md", "I would Approve this with conditions.\n")
        self.assertEqual(self.mod.check(path, "Vote:"), "NO_MARKER")
        self.assertEqual(self.mod.check(path, "Vote:", form="long"), "OK")
        path = self.write("verdict-b.md", "no decision words here\n")
        self.assertEqual(self.mod.check(path, "Vote:", form="long"), "NO_MARKER")

    def test_dir_mode_picks_up_verdicts_and_skips_logs(self):
        self.write("verdict-claude.md", "Vote: Q1 Approve\n")
        self.write("verdict-codex.md", "Vote: Q1 Reject\n")
        self.write("verdict-codex.md.stdout.log", "chatter\n")
        self.write("verdict-claude.md.stderr.log", "")
        self.write("run.log", "two-seat-review run\n")
        r = self.run_cli("--dir", str(self.tmp))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("all 2 verdict(s) collected", r.stdout)
        self.assertNotIn(".log", r.stdout)

    def test_exit_codes(self):
        good = self.write("verdict-a.md", "Vote: Q1 Approve\n")
        bad = self.write("verdict-b.md", "no marker\n")
        self.assertEqual(self.run_cli(str(good)).returncode, 0)
        r = self.run_cli(str(good), str(bad))
        self.assertEqual(r.returncode, 1)
        self.assertRegex(r.stdout, r"(?m)^NO_MARKER\s")
        self.assertEqual(self.run_cli().returncode, 2)
        empty_dir = self.tmp / "empty"
        empty_dir.mkdir()
        self.assertEqual(self.run_cli("--dir", str(empty_dir)).returncode, 2)

    def test_bundled_example_matches_what_its_readme_says(self):
        # examples/README.md: strict mode reports both verdicts as
        # NO_MARKER; they pass only the weaker --form long check.
        strict = self.run_cli("--dir", str(ROOT / "examples"))
        self.assertEqual(strict.returncode, 1, strict.stdout + strict.stderr)
        self.assertEqual(strict.stdout.count("NO_MARKER"), 2)
        long_form = self.run_cli("--form", "long", "--dir", str(ROOT / "examples"))
        self.assertEqual(long_form.returncode, 0, long_form.stdout + long_form.stderr)
        self.assertIn("all 2 verdict(s) collected", long_form.stdout)


if __name__ == "__main__":
    unittest.main()
