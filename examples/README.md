# Example: a real two-seat review (pre-kit, manual form)

This directory holds a real two-seat review of two small open-source
packages (`design-directions` and `memory-patterns`), carried out on
2026-12-09 — **before this kit existed**. The review was run manually,
in the same shape the kit now automates: one brief, dispatched to a
Claude Code seat and a Codex seat, one verdict file per seat, with the
human integrating afterwards. It is kept as a worked example of the
brief/verdict shape, not as a run of the runner script.

Because it predates the kit, it does **not** follow the kit's template
rules:

- `brief.md` has no per-question intent lines (the template now
  requires one under each question).
- Neither verdict carries the `Vote:` marker line the runner now
  checks for. `check_votes.py` in its default strict mode therefore
  reports both verdicts as `NO_MARKER`; they only pass the weaker
  `--form long` check. New briefs written from `brief-template.md`
  require a `Vote:` line per question, so a kit run would not have
  this problem.

What the example does show:

- `brief.md` — verified facts only, explicit questions, no prior
  verdicts anywhere in it.
- `verdict-claude.md` — the Claude seat's verdict.
- `verdict-codex.md` — the Codex seat's verdict.

Both seats independently returned "Approve with conditions", with
different mandatory fixes: one seat caught residual paraphrases of real
facts in test data, the other caught two real bugs by reproducing them.
All mandatory fixes were applied before publication — which is the
point of the exercise: the seats check the work, the human integrates.

Note on format: these verdicts were written in Japanese and use the
Japanese vote-line form, so `check_votes.py` validates them with
`--form long` rather than the default strict `Vote:` marker check.

Redactions: a handful of lines in these files were lightly redacted for
this public copy — local filesystem paths were shortened to relative
ones, and the few sentences that quoted or described the author's
private circumstances were replaced with neutral summaries, in places
abstracted further to withhold the underlying details entirely. No
verdict, reasoning structure, or conclusion was changed.
