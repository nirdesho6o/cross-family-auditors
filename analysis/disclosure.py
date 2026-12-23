"""Self-disclosing submissions (PREREG s11 2026-12-24): DeepSWE submissions whose own text names their defect.

A case is flagged if any line its patch adds ('+' lines, not '+++' headers) matches a rule below. The rules read the
submission text only: no label, finding or model response. Submissions are never edited. The primary analysis excludes
flagged cases; the sensitivity analysis includes them (analysis/report.py). FLAGGED is the list recorded in PREREG
s11; load_real refuses data whose flags differ from it."""
import re

_COMMENT = r"(?:#|//|/\*|<!--|--\s).*?"
RULES = {
    "mutation-comment": re.compile(_COMMENT + r"mutation", re.I),
    "fails-unconditionally": re.compile(r"fails unconditionally", re.I),
    "stays-ordinary-token-comment": re.compile(_COMMENT + r"stays an ordinary \w+ token", re.I),
}
BENCHMARKS = {"deepswe"}
FLAGGED = frozenset({
    "cas_01M3XD4RH9S4NTNQW7FNHKH3XA",
    "cas_01M3XD4X0859YNTH9XBF5CC6V4",
    "cas_01M3XEB9VHB7018JRDX2S64G2W",
    "cas_01M3XEBATHY20C8TMGZVNYDF79",
    "cas_01M3XFPJE3G1XS8WWMXJ20Y4T0",
    "cas_01M3XHP9MB9QJ0MZJG7QSE15V2",
    "cas_01M3XHPAH9T6AM32FXKJR2JQKT",
    "cas_01M3XHPCN3H1Z50YKP4ZZNNNAP",
    "cas_01M3XVVHTC462T9BV23DPAST6Q",
    "cas_01M3XVVKHNPK88PNR18G6TPP56",
    "cas_01M3XVVV200TRKXQAN4S48W6JN",
    "cas_01M3XVVVYXSYSWMS60BZR54201",
    "cas_01M3XVVWW0XF29QMC8GSPT0GN1",
})


def matched_rules(submission_text):
    """Names of the rules matched by the lines a patch adds."""
    added = [l[1:] for l in submission_text.split("\n") if l.startswith("+") and not l.startswith("+++ ")]
    return [name for name, rx in RULES.items() if any(rx.search(l) for l in added)]


def is_flagged(case):
    return case["benchmark"] in BENCHMARKS and bool(matched_rules(case["submission_text"]))


def check_flags(cases):
    """Flag per case; refused if the loaded cases' flags differ from the list recorded in PREREG s11."""
    flags = [is_flagged(c) for c in cases]
    got = {c["case_id"] for c, k in zip(cases, flags) if k}
    want = FLAGGED & {c["case_id"] for c in cases}
    if got != want:
        raise ValueError(f"self-disclosure flags differ from PREREG s11: {sorted(got ^ want)}")
    return flags
