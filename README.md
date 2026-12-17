# plainprose

A linter for the sentence shapes that make writing sound machine-generated.

Language models write in a recognisable rhythm. A sentence sets up a contrast and then knocks it down, a colon stages a reveal, and words like `seamless` and `leverage` fill the gaps. Once you notice the pattern you see it everywhere, and readers do too. plainprose finds those shapes in Markdown and text files, so you can fix them before anyone reads the draft.

It is one Python file with no dependencies. It works in a terminal, in pre-commit, in CI, and as a gate for AI agents that write documents for you.

```sh
pip install git+https://github.com/florianfreyd/plainprose
plainprose README.md docs/
```

```text
docs/plan.md:12:31: FAIL x-not-y: New work is ranked, not served in arrival order.
    fix: State the one true thing. Drop the 'not' half, or give it its own plain sentence.
docs/plan.md:18:1: WARN staccato: It failed. Twice. Nobody noticed.
    fix: Merge the short sentences into one that gives the reason with 'because'.

1 fail, 1 warn
```

## What it checks

Table 1. Rules (`plainprose --list-rules`)

| Rule | Level | Catches |
| --- | --- | --- |
| `x-not-y` | FAIL | `Ranked, not served in arrival order.` |
| `is-not-it-is` | FAIL | `A list that long is not a plan, it is storage.` |
| `isnt-its` | FAIL | `It's not a bug, it's a feature.` |
| `not-a-but` | FAIL | `This is not a rewrite, but a cleanup.` |
| `not-just-but` | FAIL | `Not just faster but also cheaper.` |
| `not-about` | FAIL | `This isn't about speed. It's about trust.` |
| `negation-reveal` | FAIL | `Fixing a bug is bounded. Building something new is not.` |
| `reassurance-clause` | FAIL | `...and that is not a judgement about you.` |
| `colon-punchline` | FAIL | `This is deliberate: ...` and `Here's the thing: ...` |
| `stock-phrase` | FAIL | `It's important to note`, `at the end of the day`, `plays a crucial role` |
| `ai-vocab` | FAIL | `delve`, `seamless`, `leverage the`, `underscores the`, `empower`, `unlock potential` |
| `em-dash` | FAIL | em-dashes and spaced dashes used as pauses |
| `divider` | FAIL | `---` rule lines between sections |
| `soft-vocab` | WARN | `robust`, `comprehensive`, `streamline`, `landscape`, `deep dive` |
| `filler-opener` | WARN | `Moreover,`, `Additionally,`, `Ultimately,`, `In conclusion,` |
| `rather-than` | WARN | a contrast carried by `rather than` |
| `staccato` | WARN | three or more very short sentences in a row |
| `number-dense` | WARN | paragraphs with more than 5 figures (`--max-numbers`) |
| `long-paragraph` | WARN | paragraphs over 4 sentences (`--max-sentences`) |

FAIL hits set exit code 1. WARN hits are advice, unless you pass `--strict`.

## The style behind the rules

The rules come from a writing standard I use for documents at work. It boils down to a few habits:

- State the one thing that is true. A sentence built on a contrast pair spends half its words on what is not the case.
- Give the reason in the same sentence with "because", and the consequence with "so".
- Put numbers next to the claim they support.
- Plain words. If a word would only appear in a press release, replace it.
- Short paragraphs, but avoid the overcorrection: three five-word sentences in a row read just as machine-made as one long contrast pair.

A clean run does not prove the text reads well. It proves the most common tells are gone, which is the part a tool can check.

## What it skips

Markdown structure is respected, so quoted material and code never trigger a hit:

- fenced and indented code, and inline code spans
- blockquotes (someone else's words)
- YAML front matter, HTML comments, URLs and link targets
- table cells, for the rules that would only flag labels

To silence a line, a rule or a whole file:

```markdown
<!-- plainprose: disable-next-line x-not-y -->
<!-- plainprose: disable em-dash -->
<!-- plainprose: off -->
```

## Use it

Table 2. Options

| Option | Effect |
| --- | --- |
| `--format text\|json\|github` | `github` prints annotations for GitHub Actions |
| `--disable rule1,rule2` | skip rules |
| `--strict` | WARN also fails |
| `--no-warn` | show FAIL hits only |
| `--max-sentences N` | long-paragraph threshold, default 4 |
| `-` as a path | read from stdin |

**pre-commit**

```yaml
repos:
  - repo: https://github.com/florianfreyd/plainprose
    rev: v1.0.0
    hooks:
      - id: plainprose
```

**GitHub Actions**

```yaml
- uses: actions/setup-python@v5
- run: pip install git+https://github.com/florianfreyd/plainprose
- run: plainprose --format github docs/
```

**With an AI agent.** Ask the agent to run `plainprose` on every document it writes and to fix all FAIL hits before handing the draft back. With Claude Code you can enforce it with a `PostToolUse` hook on `Write|Edit` that runs `plainprose` on the written `.md` file and reports the hits back to the model.

## Development

```sh
python3 -m unittest discover tests
```

Each rule has sentences it must catch and the suite has ordinary prose it must leave alone. A new rule needs both.

## License

MIT
