#!/usr/bin/env python3
"""plainprose: a linter for the sentence shapes that make prose sound machine-written.

It flags contrast-pair rhythm ("X, not Y", "is not A, it is B"), colon punchlines,
stock AI vocabulary, filler openers, em-dashes, and stacks of tiny sentences.
Markdown-aware: code, quotes, front matter, HTML comments and URLs are skipped.

    plainprose README.md docs/          lint files and folders
    plainprose --list-rules             show every rule
    plainprose --format github docs/    GitHub Actions annotations

Exit code 1 when any FAIL is found (or any WARN with --strict).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field
from typing import Callable, Iterable, Iterator

__version__ = "1.1.0"

FAIL, WARN = "FAIL", "WARN"


@dataclass(frozen=True)
class Rule:
    id: str
    severity: str
    group: str
    fix: str
    pattern: re.Pattern | None = None
    in_tables: bool = True          # table cells are labels: soft rules skip them
    example: str = ""


def rx(p: str, flags: int = re.IGNORECASE) -> re.Pattern:
    return re.compile(p, flags)


# ---------------------------------------------------------------------------
# Line rules: matched against each prose line (code, quotes, URLs removed).
# ---------------------------------------------------------------------------
LINE_RULES: list[Rule] = [
    # Contrast pairs: a sentence whose payload is "this, and not that".
    Rule("x-not-y", FAIL, "contrast",
         "State the one true thing. Drop the 'not' half, or give it its own plain sentence.",
         rx(r",\s+not\s+(?!only\b|just\b|least\b|to\s+mention\b|merely\b)[\w\"'“(]"),
         in_tables=False, example="New work is ranked, not served in arrival order."),
    Rule("is-not-it-is", FAIL, "contrast",
         "Split into two plain sentences, or keep only the true half.",
         rx(r"\b(?:is|was|are)\s+not\s+[^.,;:]{1,50},\s+(?:it|this|that|they)\s+(?:is|was|are)\b"),
         example="A list that long is not a plan, it is storage."),
    Rule("isnt-its", FAIL, "contrast",
         "Say what it is.",
         rx(r"\b(?:it|this|that)(?:'s|\s+is)\s+(?:not|never)\s+[^.]{1,40},\s*(?:it|this|that)(?:'s|\s+is)\b"),
         example="It's not a bug, it's a feature."),
    Rule("not-a-but", FAIL, "contrast",
         "State what it is and drop the 'but' half.",
         rx(r"\bnot\s+(?:a|an|the)\s+[^.,;:]{1,50},\s+but\b"),
         example="This is not a rewrite, but a cleanup."),
    Rule("not-just-but", FAIL, "contrast",
         "Say the one thing that is true.",
         rx(r"\b(?:not\s+just|isn't\s+just|is\s+not\s+just|doesn't\s+just|does\s+not\s+just|not\s+merely|not\s+only)\b[^.]{1,80}\b(?:but|it's|it\s+is)\b"),
         example="It's not just faster but also cheaper."),
    Rule("not-about", FAIL, "contrast",
         "One sentence saying what it is about.",
         rx(r"\b(?:is|it's|this\s+is)\s*n(?:o|')t\s+about\b[^.]{0,70}[.]\s*(?:It|This)\s*(?:'s|\s+is)\s+about\b"),
         example="This isn't about speed. It's about trust."),
    Rule("negation-reveal", FAIL, "contrast",
         "Make both halves positive statements, or merge them.",
         rx(r"[.!?]\s+[A-Z][^.!?]{0,60}\b(?:is|are|was|were|does|do)\s+(?:not|n't)\.", 0),
         example="Fixing a bug is bounded. Building something new is not."),
    Rule("reassurance-clause", FAIL, "contrast",
         "Delete the reassurance, or make it its own plain sentence.",
         rx(r"\b(?:and|which)\s+(?:that|this)?\s*is\s+not\s+(?:a|an)\s+(?:judgement|judgment|criticism|reflection|comment|statement)\b"),
         example="It is Tier 3, and that is not a judgement about you."),

    # Punchlines: a colon used to stage a reveal.
    Rule("colon-punchline", FAIL, "punchline",
         "Put the explanation in a plain following sentence, with 'because'.",
         rx(r"\b(?:deliberate|intentional|on\s+purpose|by\s+design|the\s+point|the\s+reason|the\s+catch|the\s+kicker|the\s+twist|the\s+result|the\s+answer|the\s+trick|the\s+secret|bottom\s+line|here'?s\s+(?:the\s+thing|why|how|what))\s*:"),
         example="Separating the two is deliberate: a quick patch gets shipped."),
    Rule("stock-phrase", FAIL, "phrase",
         "Delete it. The sentence works without it.",
         rx(r"\b(?:it\s+works\s+in\s+both\s+directions|worth\s+(?:knowing|noting|mentioning)|make\s+no\s+mistake|the\s+reality\s+is|at\s+the\s+end\s+of\s+the\s+day|let'?s\s+be\s+clear|the\s+hard\s+truth|and\s+that'?s\s+the\s+point|which\s+is\s+the\s+point|it(?:'s|\s+is)\s+important\s+to\s+(?:note|remember|understand)|needless\s+to\s+say|let'?s\s+dive\s+in|dive\s+(?:deep\s+)?into|here'?s\s+the\s+thing|plays?\s+an?\s+(?:crucial|vital|key|pivotal|important)\s+role|stands\s+as\s+a|not\s+without\s+its\s+challenges|in\s+the\s+world\s+of|a\s+journey\s+(?:of|through|into)|in\s+an\s+era\s+(?:of|where))\b"),
         example="It's important to note that the job runs nightly."),

    # Vocabulary that marks text as generated.
    Rule("ai-vocab", FAIL, "vocabulary",
         "Use the plain word.",
         rx(r"\b(?:delv(?:e|es|ed|ing)|tapestry|testament\s+to|underscor(?:e|es|ed|ing)\s+(?:the|how|that|its|our|their|this|a|an)|seamless(?:ly)?|holistic(?:ally)?|myriad|plethora|paradigm\s+shift|synerg(?:y|ies|istic)|game[- ]chang(?:er|ers|ing)|unlock(?:s|ed|ing)?\s+(?:the\s+)?(?:value|potential|insights?|growth|power)|empower(?:s|ed|ing|ment)?|foster(?:s|ed|ing)?|ever[- ]evolving|in\s+today'?s\s+(?:fast[- ]paced|digital|modern|world|landscape)|moving\s+the\s+needle|low[- ]hanging\s+fruit|circle\s+back|double[- ]edged\s+sword|crucially|leverag(?:e|es|ed|ing)\s+(?:the|our|this|their|its|your|a|an|existing|ai|data|these|those)|cutting[- ]edge|revolutioniz(?:e|es|ed|ing)|realm\s+of|embark(?:s|ed|ing)?\s+on|bustling|meticulous(?:ly)?|navigat(?:e|es|ing)\s+the\s+(?:complexities|landscape|challenges)|intricacies|pivotal|elevate(?:s|d)?\s+(?:your|the|our))\b"),
         example="We leverage a seamless pipeline to unlock insights."),
    Rule("soft-vocab", WARN, "vocabulary",
         "Usually filler. Keep it only if it carries meaning here.",
         rx(r"\b(?:robust|comprehensive|streamlin(?:e|ed|es|ing)|landscape|deep\s+dive|key\s+takeaways?|actionable\s+insights?|best[- ]in[- ]class|world[- ]class|nuanced|vibrant|intricate|crucial|vital)\b"),
         in_tables=False, example="A robust, comprehensive overview."),

    # Openers that only signal "a new point starts here".
    Rule("filler-opener", WARN, "phrase",
         "Start with the point. Use 'so' for a consequence and 'because' for a reason.",
         rx(r"(?:^|[.!?]\s+|^\s*[-*]\s+)(?:Moreover|Furthermore|Additionally|Ultimately|Importantly|Notably|Interestingly|Overall|Indeed|In\s+essence|In\s+conclusion|In\s+summary|To\s+summarize|That\s+said|With\s+that\s+in\s+mind|It\s+goes\s+without\s+saying),", 0),
         in_tables=False, example="Moreover, the cache is warm."),
    Rule("rather-than", WARN, "contrast",
         "Fine in an instruction. Rewrite if the contrast is the sentence's payload.",
         rx(r"\brather\s+than\b"), in_tables=False, example="We chose speed rather than safety."),

    # Typography
    Rule("em-dash", FAIL, "typography",
         "Use a comma, a full stop or parentheses.",
         rx(r"—|\s–\s|\s--\s", 0), in_tables=False, example="The job ran — slowly."),
]


# ---------------------------------------------------------------------------
# Block rules: need several lines (paragraph structure, dividers).
# ---------------------------------------------------------------------------
@dataclass
class Hit:
    path: str
    line: int
    col: int
    rule: str
    severity: str
    text: str
    fix: str

    def as_dict(self) -> dict:
        return self.__dict__.copy()


BLOCK_RULE_INFO = {
    "divider": Rule("divider", FAIL, "typography",
                    "Delete the rule line. Headings already separate sections.",
                    example="---"),
    "staccato": Rule("staccato", WARN, "rhythm",
                     "Merge the short sentences into one that gives the reason with 'because'.",
                     example="It failed. Twice. Nobody noticed."),
    "number-dense": Rule("number-dense", WARN, "structure",
                         "Keep the number that drives the point. Move the rest to a table or appendix.",
                         example="(a paragraph with more figures than --max-numbers)"),
    "long-paragraph": Rule("long-paragraph", WARN, "structure",
                           "Split it, or turn same-shape facts into bullets.",
                           example="(a paragraph with more sentences than --max-sentences)"),
}

ALL_RULES = {r.id: r for r in LINE_RULES} | BLOCK_RULE_INFO

SENT_SPLIT = re.compile(r"(?<=[.!?])[\"')\]]*\s+(?=[\"'(\[]?[A-Z0-9])")
WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9'’-]*")
URL = re.compile(r"https?://\S+|www\.\S+")
MD_LINK_TARGET = re.compile(r"\]\([^)]*\)")
INLINE_CODE = re.compile(r"`[^`]*`")
HTML_COMMENT = re.compile(r"<!--.*?-->")
# figures a reader has to hold in mind: 600, 4%, 6k, 1.5, EUR 6k (dates and years excluded)
NUMBER = re.compile(r"(?<![\w/-])(?!(?:19|20)\d\d\b)\d[\d,.]*(?:\s?%|k\b|m\b|bn\b)?(?![\w/-]{0,10}\d{2}-\d{2})")
DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b|\b\d{1,2}\.\d{1,2}\.\d{2,4}\b|\b\d{1,2}:\d{2}\b")
ABBREV = re.compile(r"\b(?:e\.g|i\.e|etc|vs|approx|incl|Mr|Mrs|Ms|Dr|No|Fig|Tab|Inc|Ltd|St)\.", re.IGNORECASE)

OFF = re.compile(r"<!--\s*(?:plainprose|prose-rhythm-check)\s*:\s*off\s*-->")
DISABLE_NEXT = re.compile(r"<!--\s*plainprose\s*:\s*disable-next-line(?:\s+([\w,\s-]+))?\s*-->")
DISABLE_FILE = re.compile(r"<!--\s*plainprose\s*:\s*disable\s+([\w,\s-]+?)\s*-->")


def blank(m: re.Match) -> str:
    """Replace a span with spaces so columns stay right."""
    return " " * len(m.group(0))


def clean_line(line: str) -> str:
    line = INLINE_CODE.sub(blank, line)
    line = HTML_COMMENT.sub(blank, line)
    line = MD_LINK_TARGET.sub(lambda m: "]" + " " * (len(m.group(0)) - 1), line)
    line = URL.sub(blank, line)
    return line


@dataclass
class Unit:
    """A paragraph or list item: the scope for structure rules."""
    first_line: int
    text: list[str] = field(default_factory=list)


def iter_prose(lines: list[str]) -> Iterator[tuple[int, str, str]]:
    """Yield (line_no, kind, cleaned_line). kind: prose | table | heading | divider | blank."""
    in_fence = False
    fence_mark = ""
    in_comment = False
    start = 0
    if lines and lines[0].strip() == "---":            # YAML front matter
        for i in range(1, min(len(lines), 200)):
            if lines[i].strip() in ("---", "..."):
                start = i + 1
                break
    for n in range(start, len(lines)):
        raw = lines[n]
        s = raw.strip()
        if in_comment:
            if "-->" in raw:
                in_comment = False
            yield n + 1, "blank", ""
            continue
        m = re.match(r"(`{3,}|~{3,})", s)
        if m:
            if not in_fence:
                in_fence, fence_mark = True, m.group(1)[0] * 3
            elif s.startswith(fence_mark):
                in_fence = False
            yield n + 1, "blank", ""
            continue
        if in_fence or raw.startswith("    ") and not s.startswith(("-", "*", "+")) and not re.match(r"\d+\.", s):
            yield n + 1, "blank" if in_fence else "code", ""
            continue
        if "<!--" in raw and "-->" not in raw[raw.index("<!--"):]:
            in_comment = True
            yield n + 1, "blank", ""
            continue
        if not s:
            yield n + 1, "blank", ""
        elif s.startswith(">"):
            yield n + 1, "blank", ""                     # quoted words are someone else's
        elif re.fullmatch(r"(?:-\s*){3,}|(?:\*\s*){3,}|(?:_\s*){3,}", s):
            yield n + 1, "divider", raw
        elif s.startswith("|"):
            yield n + 1, "table", clean_line(raw)
        elif s.startswith("#"):
            yield n + 1, "heading", clean_line(raw)
        elif s.startswith("<") and s.endswith(">"):
            yield n + 1, "blank", ""                     # raw HTML block
        else:
            yield n + 1, "prose", clean_line(raw)


def sentences(text: str) -> list[str]:
    protected = ABBREV.sub(lambda m: m.group(0).replace(".", "∯"), text)
    return [s.replace("∯", ".").strip() for s in SENT_SPLIT.split(protected) if s.strip()]


def lint_text(text: str, path: str = "<stdin>", disabled: Iterable[str] = (),
              max_sentences: int = 4, max_numbers: int = 5) -> list[Hit]:
    lines = text.splitlines()
    if any(OFF.search(l) for l in lines[:40]):
        return []
    off = set(disabled)
    for l in lines:
        m = DISABLE_FILE.search(l)
        if m:
            off |= {x.strip() for x in re.split(r"[,\s]+", m.group(1)) if x.strip()}

    hits: list[Hit] = []
    skip_next: set[str] | None = None
    units: list[Unit] = []
    cur: Unit | None = None

    def close_unit():
        nonlocal cur
        if cur and cur.text:
            units.append(cur)
        cur = None

    for n, kind, line in iter_prose(lines):
        raw = lines[n - 1]
        dm = DISABLE_NEXT.search(raw)
        if dm:
            skip_next = {x.strip() for x in re.split(r"[,\s]+", dm.group(1) or "") if x.strip()} or {"*"}
            continue
        skip = skip_next or set()
        skip_next = None

        if kind == "divider":
            close_unit()
            if "divider" not in off and "*" not in skip and "divider" not in skip:
                r = BLOCK_RULE_INFO["divider"]
                hits.append(Hit(path, n, 1, r.id, r.severity, raw.strip(), r.fix))
            continue
        if kind in ("blank", "code"):
            close_unit()
            continue

        for rule in LINE_RULES:
            if rule.id in off or "*" in skip or rule.id in skip:
                continue
            if kind == "table" and not rule.in_tables:
                continue
            for m in rule.pattern.finditer(line):
                snippet = line[max(0, m.start() - 35):m.end() + 35].strip()
                snippet = re.sub(r"\s{2,}", " ", snippet)
                hits.append(Hit(path, n, m.start() + 1, rule.id, rule.severity, snippet, rule.fix))

        if kind == "prose":
            is_item = bool(re.match(r"\s*(?:[-*+]|\d+[.)])\s+", line))
            if is_item or cur is None:
                close_unit()
                cur = Unit(n)
            struct = INLINE_CODE.sub("code", HTML_COMMENT.sub("", raw))
            body = re.sub(r"^\s*(?:[-*+]|\d+[.)])\s+", "", struct)
            cur.text.append(body.strip())
        else:
            close_unit()
    close_unit()

    for u in units:
        para = " ".join(u.text)
        sents = sentences(para)
        if "staccato" not in off:
            run = 0
            for s in sents:
                words = len(WORD.findall(s))
                short = 0 < words <= 5 and ":" not in s and not s.endswith("?")
                run = run + 1 if short else 0
                if run == 3:
                    r = BLOCK_RULE_INFO["staccato"]
                    hits.append(Hit(path, u.first_line, 1, r.id, r.severity, para[:90], r.fix))
                    break
        figures = NUMBER.findall(DATE.sub(" ", para))
        if "number-dense" not in off and len(figures) > max_numbers:
            r = BLOCK_RULE_INFO["number-dense"]
            hits.append(Hit(path, u.first_line, 1, r.id, r.severity,
                            f"{len(figures)} figures: {para[:70]}", r.fix))
        if "long-paragraph" not in off and len(sents) > max_sentences:
            r = BLOCK_RULE_INFO["long-paragraph"]
            hits.append(Hit(path, u.first_line, 1, r.id, r.severity,
                            f"{len(sents)} sentences: {para[:70]}", r.fix))

    hits.sort(key=lambda h: (h.line, h.col))
    return hits


TEXT_EXT = (".md", ".markdown", ".mdx", ".txt", ".rst")


def iter_files(paths: list[str]) -> Iterator[str]:
    for p in paths:
        if os.path.isdir(p):
            for root, dirs, files in os.walk(p):
                dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("node_modules", "venv", ".venv")]
                for f in sorted(files):
                    if f.lower().endswith(TEXT_EXT):
                        yield os.path.join(root, f)
        else:
            yield p


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="plainprose", description=__doc__.split("\n\n")[0])
    ap.add_argument("paths", nargs="*", help="files or folders; '-' reads stdin")
    ap.add_argument("--format", choices=("text", "json", "github"), default="text")
    ap.add_argument("--disable", default="", help="comma-separated rule ids to skip")
    ap.add_argument("--strict", action="store_true", help="WARN also fails")
    ap.add_argument("--no-warn", action="store_true", help="hide WARN hits")
    ap.add_argument("--max-sentences", type=int, default=4, help="long-paragraph threshold (default 4)")
    ap.add_argument("--max-numbers", type=int, default=5, help="number-dense threshold per paragraph (default 5)")
    ap.add_argument("--list-rules", action="store_true")
    ap.add_argument("--version", action="version", version=f"plainprose {__version__}")
    a = ap.parse_args(argv)

    if a.list_rules:
        for r in ALL_RULES.values():
            print(f"{r.id:20} {r.severity}  {r.group:11} e.g. {r.example}")
        return 0
    if not a.paths:
        ap.print_usage()
        return 2

    disabled = [x.strip() for x in a.disable.split(",") if x.strip()]
    unknown = [d for d in disabled if d not in ALL_RULES]
    if unknown:
        print(f"unknown rule id(s): {', '.join(unknown)} (see --list-rules)", file=sys.stderr)
        return 2

    all_hits: list[Hit] = []
    for p in iter_files(a.paths):
        try:
            text = sys.stdin.read() if p == "-" else open(p, encoding="utf-8").read()
        except (OSError, UnicodeDecodeError) as e:
            print(f"{p}: skipped ({e.__class__.__name__})", file=sys.stderr)
            continue
        hits = lint_text(text, p, disabled, a.max_sentences, a.max_numbers)
        if a.no_warn:
            hits = [h for h in hits if h.severity == FAIL]
        all_hits.extend(hits)

    fails = sum(h.severity == FAIL for h in all_hits)
    warns = len(all_hits) - fails
    if a.format == "json":
        print(json.dumps([h.as_dict() for h in all_hits], indent=2))
    else:
        for h in all_hits:
            if a.format == "github":
                level = "error" if h.severity == FAIL else "warning"
                print(f"::{level} file={h.path},line={h.line},col={h.col},title=plainprose {h.rule}::{h.fix} ({h.text})")
            else:
                print(f"{h.path}:{h.line}:{h.col}: {h.severity} {h.rule}: {h.text}")
                print(f"    fix: {h.fix}")
        if a.format == "text":
            print(f"\n{fails} fail, {warns} warn")
    return 1 if fails or (a.strict and warns) else 0


if __name__ == "__main__":
    sys.exit(main())
