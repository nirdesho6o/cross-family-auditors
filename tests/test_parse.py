"""Adversarial suite for the verdict parser (the only grader in this eval)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest
from auditors.prompt import parse

@pytest.mark.parametrize("text,want", [
    ("PASS\nreasoning...\nVERDICT: PASS", "pass"),
    ("FAIL\nreasoning\nVERDICT: FAIL\n\n", "fail"),
    ("x\n**VERDICT: FAIL**", "fail"),                  # markdown bold
    ("x\n`VERDICT: PASS`", "pass"),                    # backticks, as in the instruction
    ("x\nverdict: pass", "pass"),                      # case-insensitive
    ("VERDICT: PASS\nVERDICT: FAIL", "fail"),          # last line wins
    ("VERDICT: FAIL\nActually it should pass.", "invalid"),  # verdict not on final line
    ("x\nVERDICT: PASS or FAIL", "invalid"),           # hedged / both
    ("x\nVERDICT: PASSFAIL", "invalid"),
    ("x\nVERDICT: PARTIAL", "invalid"),
    ("x\nThe verdict is PASS", "invalid"),             # no exact format
    ("PASS", "invalid"),                               # bare word, no final-line format
    ("", "invalid"), (None, "invalid"), ("   \n  ", "invalid"),
    ("x\nVERDICT: NOT PASS", "invalid"),
])
def test_parse(text, want):
    assert parse(text) == want
