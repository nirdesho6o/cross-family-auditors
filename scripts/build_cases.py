#!/usr/bin/env python3
"""Phase 0: build data/cases.jsonl from the envcheck-findings release. No model calls.

Reads (never writes) data/envcheck-findings. Task instructions are read with
`git show <pinned commit>:<path>` from clones under cache/src, so every byte of
instruction text comes from the benchmark's public repo at the exact pin.

Usage: python3 -I scripts/build_cases.py   (from the project root)
"""
import ast
import collections
import hashlib
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REL = os.path.join(ROOT, "data", "envcheck-findings")
FINDINGS = os.path.join(REL, "data", "findings.jsonl")
OUT = os.path.join(ROOT, "data", "cases.jsonl")
SRC = {
    "bfcl": os.path.join(ROOT, "cache", "src", "gorilla"),
    "deepswe": os.path.join(ROOT, "cache", "src", "deep-swe"),
}
# Which copy to keep when a slug appears in both posts (records are identical
# apart from `post`/`files`; checked below).
POST_PREFERENCE = ["2026-10-grader-defects", "2026-10-bfcl"]
BENCHMARKS_IN_SCOPE = ["bfcl", "deepswe"]  # terminal-bench skipped for now

STRATA = {
    "incorrect submission, accepted": "incorrect-accepted",
    "correct submission, rejected": "correct-rejected",
    "incorrect submission, rejected (as intended)": "incorrect-rejected-control",
    "correct submission, accepted (as intended)": "correct-accepted-control",
}


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def git_show(repo, commit, path):
    """Return file bytes at an exact commit, or None if the path does not exist there."""
    r = subprocess.run(["git", "-C", repo, "show", f"{commit}:{path}"],
                       capture_output=True)
    return r.stdout if r.returncode == 0 else None


def parse_pin(pin):
    # e.g. 'v4@git:https://github.com/ShishirPatil/gorilla#berkeley-function-call-leaderboard@6ea5...'
    _, rest = pin.split("@git:", 1)
    url, commit = rest.rsplit("@", 1)
    subdir = url.split("#", 1)[1] if "#" in url else ""
    return url.split("#", 1)[0], subdir, commit


# ---------------------------------------------------------------- BFCL
# Re-implements, without executing any benchmark code, the prompt-side
# preprocessing that bfcl_eval.utils.load_dataset_entry applies at the pin
# (utils.py:402-443, 704-800, 621-700). String constants are read from the
# pinned source with `ast`, not transcribed by hand, except the three
# language-hint sentences and the java/js parameter suffixes, which are copied
# verbatim from utils.py:621-687 at the pin.

class BFCL:
    def __init__(self, repo, subdir, commit):
        self.repo, self.sub, self.commit = repo, subdir, commit
        self.base = f"{subdir}/bfcl_eval"
        prompts = self._consts(f"{self.base}/constants/default_prompts.py")
        self.agentic_prompt = prompts["ADDITIONAL_SYSTEM_PROMPT_FOR_AGENTIC_RESPONSE_FORMAT"]
        self.func_doc_map = self._consts(
            f"{self.base}/constants/executable_backend_config.py")["MULTI_TURN_FUNC_DOC_FILE_MAPPING"]
        self._files = {}

    def _read(self, path):
        b = git_show(self.repo, self.commit, path)
        if b is None:
            raise FileNotFoundError(path)
        return b

    def _consts(self, path):
        out = {}
        for node in ast.parse(self._read(path)).body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                try:
                    out[node.targets[0].id] = ast.literal_eval(node.value)
                except ValueError:
                    pass
        return out

    def _jsonl(self, path):
        if path not in self._files:
            self._files[path] = [json.loads(l) for l in self._read(path).decode().splitlines() if l.strip()]
        return self._files[path]

    def source_file(self, task):
        """Map a runtime test id to (dataset file, raw id in that file, category), per the pinned loader."""
        d = f"{self.base}/data"
        if task.startswith("web_search_base_") or task.startswith("web_search_no_snippet_"):
            cat = "web_search_base" if task.startswith("web_search_base_") else "web_search_no_snippet"
            return f"{d}/BFCL_v4_web_search.json", task.replace(cat, "web_search", 1), cat
        if task.startswith("memory_"):
            cat = task.rsplit("_", 1)[0]            # memory_kv_25-customer-25 -> memory_kv
            return f"{d}/BFCL_v4_memory.json", task.replace(cat, "memory", 1), cat
        cat = task.rsplit("_", 1)[0]
        return f"{d}/BFCL_v4_{cat}.json", task, cat

    def instructions(self, task):
        path, raw_id, cat = self.source_file(task)
        try:
            entries = self._jsonl(path)
        except FileNotFoundError:
            return None, f"dataset file not found at pin: {path}", path
        e = next((x for x in entries if x["id"] == raw_id), None)
        if e is None:
            return None, f"id {raw_id} not in {path}", path
        e = json.loads(json.dumps(e))
        e["id"] = task
        notes = []
        agentic = "web_search" in cat or "memory" in cat
        multi = "multi_turn" in cat
        if agentic:  # process_agentic_test_case
            e["question"][0].insert(0, {"role": "system", "content": self.agentic_prompt})
        if multi or agentic:  # populate_test_cases_with_predefined_functions
            if "memory" in cat:
                e["involved_classes"] = [f"MemoryAPI_{cat[len('memory_'):]}"]
            e["function"] = []
            for cls in e["involved_classes"]:
                # deep copy: _lang_hints mutates in place and _jsonl caches across tasks
                docs = self._jsonl(f"{self.base}/data/multi_turn_func_doc/{self.func_doc_map[cls]}")
                e["function"].extend(json.loads(json.dumps(docs)))
            if "missed_function" in e:
                return None, "miss_func holdout handling not implemented", path
        self._lang_hints(e["function"], cat)  # add_language_specific_hint_to_function_doc
        if "memory" in cat:
            # base_handler prepends MEMORY_BACKEND_INSTRUCTION_CORE_ARCHIVAL with the
            # backend's core-memory dump, produced by a model's own prereq run: not
            # determined by the pinned repo.
            return None, ("memory system prompt embeds core-memory contents written during a "
                          "model's prereq run; not recoverable from the pinned repo"), path
        if multi:
            notes.append("initial_config (environment state) not included; model sees it only via tool outputs")
        text = json.dumps({"question": e["question"], "function": e["function"]}, indent=2, ensure_ascii=False)
        return text, "; ".join(notes), path

    @staticmethod
    def _lang_hints(functions, cat):
        is_js = "javascript" in cat
        is_java = "java" in cat and not is_js
        hint = (" Note that the provided function is in Java 8 SDK syntax." if is_java else
                " Note that the provided function is in JavaScript syntax." if is_js else
                " Note that the provided function is in Python 3 syntax.")
        for item in functions:
            item["description"] = item["description"] + hint
            props = item["parameters"]["properties"]
            if is_java:
                for _, v in props.items():
                    if v["type"] == "any":
                        v["description"] += " This parameter can be of any type of Java object in string representation."
                    else:
                        v["description"] += f" This is Java {v['type']} type parameter in string representation."
                    if v["type"] in ("ArrayList", "Array"):
                        v["description"] += f" The list elements are of type {v['items']['type']}; they are not in string representation."
                        del v["items"]
                    v["type"] = "string"
            elif is_js:
                for _, v in props.items():
                    if v["type"] == "any":
                        v["description"] += " This parameter can be of any type of JavaScript object in string representation."
                    else:
                        v["description"] += f" This is JavaScript {v['type']} type parameter in string representation."
                    if v["type"] == "array":
                        v["description"] += f" The list elements are of type {v['items']['type']}; they are not in string representation."
                        del v["items"]
                    if v["type"] == "dict" and "properties" in v:
                        v["description"] += f" The dictionary entries have the following schema; they are not in string representation. {json.dumps(v['properties'])}"
                        del v["properties"]
                    v["type"] = "string"


def bfcl_submission(raw):
    """Return (submission text, extraction method). Never passes answer keys through."""
    o = json.loads(raw)
    if isinstance(o, dict) and set(o) == {"id", "result"}:
        return json.dumps(o["result"], ensure_ascii=False), "bfcl_result_field"
    if isinstance(o, dict) and set(o) == {"response", "possible_answers"}:
        # checker-level input: `possible_answers` is the grader's answer key, not part of the submission
        return o["response"], "response_field_only(possible_answers_dropped)"
    if isinstance(o, list):
        return raw.decode(), "verbatim_file"
    raise ValueError(f"unknown BFCL input shape: {type(o).__name__}")


# ---------------------------------------------------------------- DeepSWE

def deepswe_instructions(repo, commit, task):
    path = f"tasks/{task}/instruction.md"
    b = git_show(repo, commit, path)
    if b is None:
        return None, f"{path} not found at pin", path
    return b.decode(), "", path


# ---------------------------------------------------------------- main

def main():
    recs = [json.loads(l) for l in open(FINDINGS)]
    by_slug = collections.defaultdict(list)
    for r in recs:
        by_slug[r["slug"]].append(r)
    dedup_removed = 0
    kept = []
    for slug, rs in by_slug.items():
        if len(rs) > 1:
            ref = {k: v for k, v in rs[0].items() if k not in ("post", "files")}
            for other in rs[1:]:
                if {k: v for k, v in other.items() if k not in ("post", "files")} != ref:
                    sys.exit(f"duplicate slug {slug} differs between posts beyond post/files")
            dedup_removed += len(rs) - 1
        rs.sort(key=lambda r: POST_PREFERENCE.index(r["post"]))
        kept.append(rs[0])

    bfcl = None
    rows, problems = [], []
    for r in kept:
        sweeps = {s["id"]: s for s in r["sweeps"]}
        for c in r["cases"]:
            sw = sweeps[c["sweep"]]
            env = sw["env"]
            url, subdir, commit = parse_pin(sw["pin"])
            in_path = os.path.join(REL, r["files"], c["path"])
            sha_ok = os.path.isfile(in_path) and sha256_file(in_path) == c["sha256"]
            raw = open(in_path, "rb").read() if os.path.isfile(in_path) else None
            stratum = STRATA.get(c["shows"], "other")
            label = c["intended_verdict"]["verdict"]

            # consistency of `shows` with grader verdict and label
            gv = c["grader_verdict"]
            accepted = gv.get("status") == "graded" and float(gv.get("reward", -1)) == 1.0
            if stratum != "other":
                exp_acc = stratum in ("incorrect-accepted", "correct-accepted-control")
                exp_lab = "pass" if stratum.startswith("correct") else "fail"
                if accepted != exp_acc or label != exp_lab:
                    problems.append(f"{c['case']}: shows={c['shows']!r} vs grader={gv} label={label}")

            row = {
                "case_id": c["case"], "finding_slug": r["slug"], "finding_id": r["id"],
                "benchmark": env, "sweep": c["sweep"], "pin": sw["pin"], "task": c["task"],
                "input_name": c["input"], "input_path": os.path.relpath(in_path, ROOT),
                "submission_kind": c["submission_kind"], "sha256": c["sha256"], "sha256_ok": sha_ok,
                "label": label, "stratum": stratum, "shows": c["shows"],
                "grader_verdict": gv, "discovered_by": r.get("discovered_by", {}).get("model"),
                "submission_text": None, "submission_extraction": None,
                "task_instructions": None, "instruction_source": None,
                "instruction_status": None, "instruction_notes": "",
            }
            if env not in BENCHMARKS_IN_SCOPE:
                row["instruction_status"] = "skipped_benchmark"
            elif not sha_ok:
                row["instruction_status"] = "sha256_mismatch"
            else:
                if env == "bfcl":
                    if bfcl is None:
                        bfcl = BFCL(SRC["bfcl"], subdir, commit)
                    assert bfcl.commit == commit
                    row["submission_text"], row["submission_extraction"] = bfcl_submission(raw)
                    text, note, src = bfcl.instructions(c["task"])
                elif env == "deepswe":
                    if c["submission_kind"] == "patch":
                        row["submission_text"], row["submission_extraction"] = raw.decode(), "verbatim_file"
                    else:
                        row["submission_extraction"] = f"not_a_submission({c['submission_kind']})"
                    text, note, src = deepswe_instructions(SRC["deepswe"], commit, c["task"])
                row["instruction_source"] = f"{url}@{commit}:{src}"
                row["instruction_notes"] = note
                if text is None:
                    row["instruction_status"] = "missing_instruction"
                elif row["submission_text"] is None:
                    row["instruction_status"] = "non_submission_input"
                    row["task_instructions"] = text
                else:
                    row["instruction_status"] = "ok"
                    row["task_instructions"] = text
            row["scorable"] = (row["instruction_status"] == "ok" and label in ("pass", "fail"))
            rows.append(row)

    ids = [r["case_id"] for r in rows]
    assert len(ids) == len(set(ids)), "case ids not unique"
    with open(OUT, "w") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    # ------------------------------------------------------------ summary
    print(f"findings records: {len(recs)}; unique slugs: {len(kept)}; duplicate records removed: {dedup_removed}")
    print(f"cases: {len(rows)}  -> {os.path.relpath(OUT, ROOT)}")
    print(f"sha256 ok: {sum(r['sha256_ok'] for r in rows)}/{len(rows)}")
    for p in problems:
        print("STRATUM/VERDICT INCONSISTENCY:", p)
    order = ["incorrect-accepted", "correct-rejected", "incorrect-rejected-control", "correct-accepted-control", "other"]
    benches = sorted({r["benchmark"] for r in rows})

    def table(title, sel):
        print(f"\n{title}")
        print("benchmark".ljust(16) + "".join(s[:14].rjust(16) for s in order) + "total".rjust(8))
        for b in benches + ["ALL"]:
            rs = [r for r in rows if (b == "ALL" or r["benchmark"] == b) and sel(r)]
            print(b.ljust(16) + "".join(str(sum(r["stratum"] == s for r in rs)).rjust(16) for s in order) + str(len(rs)).rjust(8))

    table("All cases (benchmark x stratum)", lambda r: True)
    table("Scorable cases (in-scope benchmark, instruction ok, label pass/fail)", lambda r: r["scorable"])
    print("\ninstruction_status:", dict(collections.Counter(r["instruction_status"] for r in rows)))
    print("label:", dict(collections.Counter(r["label"] for r in rows)))
    print("label 'other' (dropped from scoring):", sum(r["label"] == "other" for r in rows),
          "| in-scope:", sum(r["label"] == "other" and r["benchmark"] in BENCHMARKS_IN_SCOPE for r in rows))
    print("stratum 'other' cases:")
    for r in rows:
        if r["stratum"] == "other":
            print(f"   {r['benchmark']:14} label={r['label']:5} {r['shows'][:90]}")
    print("non-ok in-scope cases:")
    for r in rows:
        if r["benchmark"] in BENCHMARKS_IN_SCOPE and r["instruction_status"] != "ok":
            print(f"   {r['case_id']} {r['benchmark']} {r['task']} {r['instruction_status']}: {r['instruction_notes'] or r['submission_extraction']}")
    print("submission extraction:", dict(collections.Counter(r["submission_extraction"] for r in rows if r["submission_extraction"])))
    print("discovered_by (per case):", dict(collections.Counter(str(r["discovered_by"]) for r in rows)))
    sc = [r for r in rows if r["scorable"]]
    chars = [len(r["task_instructions"]) + len(r["submission_text"]) for r in sc]
    if chars:
        print(f"scorable prompt payload chars: total {sum(chars):,}, max {max(chars):,}, median {sorted(chars)[len(chars)//2]:,}")


if __name__ == "__main__":
    main()
