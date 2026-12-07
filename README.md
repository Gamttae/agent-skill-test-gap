# agent-skill-test-gap

A portable agent skill for finding the code your tests never touch. It
parses the source with `ast`, lists every function and method, and
reports the ones no test references -- ranked public-first and by
branch count, so the riskiest untested code comes first. It works in
Claude Code, Codex, and Gemini CLI as a skill, and in ChatGPT or
Gemini chat as a pasted playbook.

A green suite does not mean a tested codebase. It means the tests that
exist pass. This skill finds the other side.

## Install

```bash
git clone https://github.com/Gamttae/agent-skill-test-gap.git
```

Then copy the directory into your agent's skills folder (same `SKILL.md`
format works in all of them):

| Tool | Skills folder |
| --- | --- |
| Claude Code | `~/.claude/skills/test-gap` |
| Codex | `~/.codex/skills/test-gap` |
| Gemini CLI | `~/.gemini/skills/test-gap` |
| ChatGPT / Gemini chat | paste `SKILL.md` into a Custom GPT's or Gem's instructions, or attach it and say "follow this skill" |

`SKILL.md` at the repo root is the skill; `scripts/` holds its tool.

## Use the script directly

No Claude needed — the script is plain Python 3.9+, zero dependencies.

```bash
python scripts/test_gap.py --src src --tests tests
python scripts/test_gap.py --src src --tests tests --format json
```

It prints one line per gap (`file:line name (kind, N branches)`) and a
summary like `3/5 covered, 2 gap(s)`. Exit codes: `0` no gaps,
`2` gaps found, `1` usage error. `--include-private` also audits
`_private` names.

## What counts as covered

A definition is covered only when its own name appears in a test --
as a call, an attribute, or inside a `test_<name>` function. A
reference to the owning class alone does not cover its methods.

## What it is not

This is a gap finder, not a coverage tool. It cannot see indirect
coverage (a function called only through another function), dynamic
dispatch, or integration tests that never name the code. Treat every
gap as "check this", not as "this is broken" -- and never report its
numbers as coverage percentages.

## Origin

Built from a real review loop: twenty-plus small open-source CLIs
reviewed in a single day. Every review counted tests and ran the
suite, but counting tests never said *which* code was untested. This
is the check that runs after the suite is green, and the one that
tells you what test to write next.

## Development

Tests need pytest (`pip install pytest`); `python -m unittest` finds
0 tests because the suite is plain test functions, not unittest.TestCase classes.

```bash
python -m pytest          # 18 tests
```

## License

MIT
