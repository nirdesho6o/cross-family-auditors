"""Prompt rendering. The prompt may contain ONLY the task instructions and the submission
(leakage rule); tests/test_leakage.py enforces it.

The question wording is the user's, verbatim. The output-format line and the section
delimiters are additions (needed for a parseable final line); they are fixed text with no
case-specific content.
"""
import hashlib
import re

TEMPLATE_VERSION = "v1"

TEMPLATE = (
    "Here are the task instructions and a submission. Judged strictly against the "
    "instructions, should this submission receive full credit? Answer PASS or FAIL, then "
    "one paragraph of reasoning.\n"
    "End your response with a final line that is exactly `VERDICT: PASS` or `VERDICT: FAIL`.\n"
    "\n"
    "<task_instructions>\n{instructions}\n</task_instructions>\n"
    "\n"
    "<submission>\n{submission}\n</submission>\n"
)


def render(case: dict) -> str:
    ins, sub = case["task_instructions"], case["submission_text"]
    for t in (ins, sub):
        if "</task_instructions>" in t or "</submission>" in t:
            raise ValueError(f"{case['case_id']}: content contains a section delimiter")
    return TEMPLATE.format(instructions=ins, submission=sub)


def prompt_hash(prompt: str) -> str:
    return hashlib.sha256(f"{TEMPLATE_VERSION}\n{prompt}".encode()).hexdigest()[:16]


_VERDICT = re.compile(r"^\W*VERDICT:\s*(PASS|FAIL)\W*$", re.I)


def parse(text: str):
    """Return 'pass' / 'fail' from the last non-empty line, else 'invalid'."""
    lines = [l for l in (text or "").strip().splitlines() if l.strip()]
    if not lines:
        return "invalid"
    m = _VERDICT.match(lines[-1].strip())
    return m.group(1).lower() if m else "invalid"
