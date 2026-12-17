"""Each rule must catch its shape and leave ordinary prose alone.

Run: python3 -m unittest discover tests
"""
import os
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import plainprose as pp  # noqa: E402


def rules(text: str) -> set[str]:
    return {h.rule for h in pp.lint_text(text)}


MUST_FLAG = {
    "x-not-y": ["New work is ranked, not served in arrival order.",
                "The fix lives in the parser, not the renderer."],
    "is-not-it-is": ["A list that long is not a plan, it is storage."],
    "isnt-its": ["It's not a bug, it's a feature."],
    "not-a-but": ["This is not a rewrite, but a cleanup of the old code."],
    "not-just-but": ["It's not just faster but also cheaper.",
                     "The tool not only checks links but also fixes them."],
    "not-about": ["This isn't about speed. It's about trust."],
    "negation-reveal": ["Fixing a bug is a bounded job. Building something new is not."],
    "reassurance-clause": ["It is Tier 3, and that is not a judgement about the person asking."],
    "colon-punchline": ["Separating the two is deliberate: a quick patch is how bugs ship.",
                        "Here's the thing: nobody reads the logs."],
    "stock-phrase": ["It's important to note that the job runs nightly.",
                     "At the end of the day, the numbers matter.",
                     "Caching plays a crucial role in latency."],
    "ai-vocab": ["We leverage the existing pipeline.",
                 "Let us delve into the results.",
                 "The data underscores the need for tests.",
                 "A seamless experience for every user."],
    "soft-vocab": ["We built a robust and comprehensive pipeline."],
    "filler-opener": ["The cache is warm. Moreover, the index is small.",
                      "Additionally, the job retries twice."],
    "rather-than": ["We chose speed rather than safety."],
    "em-dash": ["The job ran — slowly.", "The job ran -- slowly."],
    "divider": ["Intro text.\n\n---\n\nMore text."],
    "staccato": ["It failed. Twice. Nobody noticed. Then we fixed it."],
    "number-dense": ["Orders rose 4% to 620 a day, AOV fell 2% to 6.10, churn hit 12% and 40 stores reported."],
    "long-paragraph": ["One fact. " * 2 + "Two facts here now. Three facts here now. Four facts here now. Five facts here now."],
}

MUST_PASS = [
    # plain declaratives with reasons and consequences
    "The import failed because the file had a byte-order mark, so I stripped it before parsing.",
    "I would keep two separate products, because the price and margin split stays visible.",
    "Orders were flat at about 600 a day in April and May (lower in the first month).",
    # negations that are not contrast pairs
    "The service does not retry, so a failed call is lost.",
    "Whether or not the flag is set, the job runs.",
    "Plenty of options exist, not least the built-in one.",
    "It is fast, not only on large files but on small ones too, which surprised me.",  # caught by not-just-but instead
    # vocabulary in a literal or technical sense
    "Column names use underscores between words.",
    "Operating leverage rises with fixed costs.",
    "The landing page loads in 200 ms.",
    # en dash in a numeric range and hyphenated words
    "Expect 2–3 retries on a cold start.",
    "A well-known trade-off.",
    # dates and years are not data points
    "On 2026-12-17 and again in 2027 the job ran at 03:00 for 5 minutes.",
    # adjectives that look like openers, label lines and questions
    "Overall MAPE is 15.2% against a target of 16%.",
    "Type: table. Schema: raw. Tags: daily. Owner: data.",
    "Does it use Bash? Read? Write? Edit?",
    # abbreviations do not split sentences
    "Use a tool, e.g. a linter, and fix the hits, i.e. all of them, before review.",
]


class TestRules(unittest.TestCase):
    def test_each_rule_catches_its_shape(self):
        for rule, samples in MUST_FLAG.items():
            for s in samples:
                with self.subTest(rule=rule, text=s):
                    self.assertIn(rule, rules(s))

    def test_plain_prose_passes(self):
        for s in MUST_PASS:
            with self.subTest(text=s):
                got = rules(s) - {"not-just-but"} if "not only" in s else rules(s)
                self.assertEqual(got, set())

    def test_every_rule_has_a_sample(self):
        self.assertEqual(set(MUST_FLAG), set(pp.ALL_RULES))


class TestMarkdown(unittest.TestCase):
    def test_code_quotes_comments_urls_and_front_matter_are_skipped(self):
        doc = "\n".join([
            "---",
            "title: A — B",
            "---",
            "Plain intro.",
            "```",
            "x = 1  # fast, not slow",
            "```",
            "> Quoted: it is not a plan, it is storage.",
            "Run `make it fast, not slow` first.",
            "<!-- reviewer note — later -->",
            "See https://example.com/a—b for details.",
        ])
        self.assertEqual(rules(doc), set())

    def test_table_cells_skip_soft_rules(self):
        doc = "| Shape | Example |\n|---|---|\n| X, not Y | Ranked, not served |"
        self.assertEqual(rules(doc), set())

    def test_list_items_are_separate_units(self):
        doc = "- Short item.\n- Another one.\n- And a third.\n- Fourth."
        self.assertNotIn("staccato", rules(doc))

    def test_file_off_switch(self):
        self.assertEqual(rules("<!-- plainprose: off -->\nRanked, not served."), set())

    def test_disable_next_line(self):
        doc = "<!-- plainprose: disable-next-line x-not-y -->\nRanked, not served."
        self.assertEqual(rules(doc), set())
        doc = "<!-- plainprose: disable-next-line -->\nRanked, not served — today."
        self.assertEqual(rules(doc), set())

    def test_disable_rule_for_file(self):
        doc = "<!-- plainprose: disable em-dash -->\nThe job ran — slowly."
        self.assertEqual(rules(doc), set())


class TestCli(unittest.TestCase):
    def run_cli(self, *args, stdin=""):
        exe = os.path.join(os.path.dirname(__file__), "..", "plainprose.py")
        return subprocess.run([sys.executable, exe, *args], input=stdin, capture_output=True, text=True)

    def test_exit_codes(self):
        self.assertEqual(self.run_cli("-", stdin="Plain text here.").returncode, 0)
        self.assertEqual(self.run_cli("-", stdin="Ranked, not served.").returncode, 1)
        self.assertEqual(self.run_cli("-", stdin="We chose speed rather than safety.").returncode, 0)
        self.assertEqual(self.run_cli("--strict", "-", stdin="We chose speed rather than safety.").returncode, 1)

    def test_github_format(self):
        out = self.run_cli("--format", "github", "-", stdin="Ranked, not served.").stdout
        self.assertTrue(out.startswith("::error file=-,line=1"))

    def test_unknown_rule_is_an_error(self):
        self.assertEqual(self.run_cli("--disable", "nope", "-").returncode, 2)


if __name__ == "__main__":
    unittest.main()
