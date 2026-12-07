---
name: test-gap
description: "Find the code your tests never touch: parse the source with AST, list every function and method, and report the ones no test references, ranked public-first and by branch count. Works in Claude Code, Codex, and Gemini CLI as a skill, and in ChatGPT or Gemini chat as a pasted playbook. Use when a suite is green but you suspect it is thin, before a release, or when deciding what test to write next."
---

# Test gap audit

A green suite does not mean a tested codebase. It means the tests that
exist pass. This skill finds the other side: the functions and methods
no test ever names, so you can decide what to cover next instead of
guessing.

## When to use it

- The suite is green but you suspect it is thin.
- Before a release, to check what ships untested.
- When deciding what test to write next.
- After a review that says "add tests" without saying which ones.

## How it works

The audit is static -- it reads code, it does not run it:

1. Parse every `.py` file under the source directory with `ast` and
   list every function and method: file, line, and a branch count
   (`if` / `for` / `while` / `try` / `with` / boolean operators).
2. Parse every `.py` file under the test directory and collect every
   name it mentions: identifiers, attributes, and test function
   names (`test_foo_bar` counts as a reference to `foo_bar`).
3. A definition is covered only when its own name appears in a test.
   A reference to the owning class alone does not cover its methods.
4. Report the gaps ranked public-first, then by branch count -- the
   riskiest untested code comes first.

```bash
python scripts/test_gap.py --src src --tests tests
```

Output:

```
src/pkg/core.py:42 parse_input (function, 5 branches)
src/pkg/core.py:88 Cache.get (method, 2 branches)
3/5 covered, 2 gap(s)
```

Exit codes: `0` no gaps, `2` gaps found, `1` usage error.
`--format json` prints the full report. `--include-private` also
audits `_private` names (excluded by default).

## What counts as covered -- and what does not

Covered: a test calls the function, accesses it as an attribute, or
is named `test_<function>`.

Not covered by this audit, and stated honestly as such:

- **Indirect coverage.** A function called only through another
  function looks uncovered here even if a test exercises it through
  that path. Check the gap before writing a test for it.
- **Dynamic dispatch.** `getattr`, registries, and plugin hooks are
  invisible to a name search.
- **Integration tests** that exercise code without naming it.

This is a gap finder, not a coverage tool. It answers "what has no
test that names it", not "what is untested". Never report its numbers
as coverage percentages.

## Workflow

### 1. Run the audit

```bash
python scripts/test_gap.py --src src --tests tests
```

### 2. Check the top gaps before writing tests

Take the first three gaps and, for each one, answer in one line:
does a test exercise it indirectly, or is it genuinely untested?
Drop the indirectly-covered ones from the list -- do not write a
test for code that already has one.

### 3. Write one test per gap, riskiest first

Public functions first, then the most branched code. A test that
names the function and asserts on one real behaviour is enough to
close a gap; a test that only calls it and asserts nothing is not.

### 4. Re-run until the list is empty or deliberate

```bash
python scripts/test_gap.py --src src --tests tests
```

A gap that stays is a decision, not an oversight: note why it is
untested (dead code, trivial getter, covered by an integration test)
in a comment or in the review, so the next audit does not re-open it.

## Rules

- Never claim a coverage percentage from this audit. It counts
  name references, not executed lines.
- Never mark a gap closed by renaming a test. The test has to
  exercise the function.
- Do not audit generated code, vendored code, or `__pycache__` --
  the script already skips `.git`, `__pycache__`, and virtualenvs.
- Syntax-broken files are skipped, not reported as gaps. Fix the
  syntax first.

## Scripts

- `scripts/test_gap.py` -- stdlib-only gap finder (`ast`, no
  dependencies), `--format json`, `--include-private`, exit
  `0`/`2`/`1`.

Runs on Python 3.9+ with no dependencies. Tests live in `tests/`
and use pytest.

## Using this skill outside Claude Code

The skill is plain Markdown plus one standalone script, so it works
anywhere:

- **Claude Code:** copy this directory to `~/.claude/skills/test-gap/`
- **Codex:** copy it to `~/.codex/skills/test-gap/`
- **Gemini CLI:** copy it to `~/.gemini/skills/test-gap/`
- **ChatGPT / Gemini chat:** paste this file into a Custom GPT's or a
  Gem's instructions (or attach it and say "follow this skill"), then
  run the script in a terminal.

## Example: the review loop this skill was built from

Twenty-plus small open-source CLIs were reviewed in a single day.
Every review counted tests and ran the suite -- but counting tests
never said *which* code was untested. This skill closes that gap:
it is the check that runs after the suite is green, and it is the
one that tells you what test to write next.
