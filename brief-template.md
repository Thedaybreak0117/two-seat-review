# Review brief: <topic> (<YYYY-MM-DD>)

- Date: <YYYY-MM-DD>
- Topic: <what is being decided, in one sentence>
- What this review decides: <the decision or work the answers will feed>
- Requested by: <name or role>
- Identifiers: <commit SHAs, file paths, artefact IDs — whatever points
  unambiguously at the thing under review>

## Background (verified facts only)

<!-- Facts only. Attach a source or evidence to each fact (a file, a
     command and its output, an official document, a measured value).
     Keep interpretation and guesses out of this section.
     Do NOT include prior verdicts or another reviewer's conclusions —
     the first reviewer must not be handed a prior judgement. -->

- <fact 1> (source: <path / command / URL>)
- <fact 2> (measured: <value and measurement conditions>)

## Requirements and constraints

<!-- The yardsticks for the decision: requirements, constraints, standing
     rules. For code, state the target commit and whether uncommitted
     changes exist.
     Put one intent line at the top of this section: what these
     requirements protect, and what counts as success. Do not rephrase
     headings or steer towards a preferred answer. -->

Intent: <what these requirements protect; what counts as success>

- <requirement / constraint 1>
- <requirement / constraint 2>

## Questions

<!-- Put one intent line directly under each question (required): what
     the question decides, and what counts as success. Intent lines are
     optional in fact-listing sections; there, mark them "Intent:" on
     their own line so they are not mistaken for facts. -->

Q1. <question, phrased so it can be answered yes / no / with conditions>
Intent: <what this decides; what counts as success>

Q2. <question>
Intent: <what this decides; what counts as success>

## Not yet verified

<!-- List honestly what could not be confirmed and what evidence is
     missing. Reviewers may treat anything listed here as unknown. -->

- <unverified point 1>

## Answer format

- For each question, answer Approve / Reject / Approve with conditions,
  with brief reasons. For "with conditions", list every condition.
- Begin the answer to each question with a line of the form
  `Vote: Q1 Approve` (or `Reject` / `Approve with conditions`) — the
  runner checks for the `Vote:` marker, and a verdict without it counts
  as not collected.
- Separate facts from guesses (cite evidence for facts; mark guesses as
  guesses).
- For each requirement, state the scope you checked, your evidence
  (execution results or static inspection), and what you did not check.
  If an important requirement has no evidence, answer "cannot judge"
  for it and name the missing material.
- Do not invent facts that are not in this brief. If material is
  missing, judge within what you received and state what is missing.
- Text only. Do not create or modify files and do not run commands
  beyond read-only inspection.
