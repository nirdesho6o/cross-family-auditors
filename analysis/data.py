"""Build the analysis dataset: cases x models verdict matrix plus labels, findings and answerability.

The same Dataset is built from real files (load_real) or from synthetic inputs
(analysis/synthetic.py). Real data is refused unless analysis/APPROVED_REAL_RUN exists: the user
creates that file when the analysis code has been reviewed and accuracy may be computed.
"""
import json
import os
from dataclasses import dataclass, field

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APPROVAL = os.path.join(ROOT, "analysis", "APPROVED_REAL_RUN")
RESULTS = os.path.join(ROOT, "results")
RAW_MANIFEST = os.path.join(ROOT, "results", "raw_manifest.json")   # committed after the last model call
FROZEN_TAG = "data-frozen-v1"   # annotated tag on the commit that added the manifest
# review-3: pinned in code, so re-tagging, a shadow ref (refs/data-frozen-v1) or a regenerated manifest is
# refused; changing the pin is a visible code edit.
FROZEN_REF = "refs/tags/" + FROZEN_TAG
FROZEN_COMMIT = "a486a685e0f639aced7242a77384f6c72d83b37d"
FROZEN_MANIFEST_SHA256 = "ce1d25497d8e01be132cea6494fad35f7eabfa24ebe95469b624b19bc963f991"
ANSWERABILITY = os.path.join(ROOT, "data", "answerability_final.jsonl")
ANSWERABILITY_META = os.path.join(ROOT, "data", "answerability_final.meta.json")
VERDICTS = ("pass", "fail", "invalid")


@dataclass
class Dataset:
    case_ids: list            # n cases
    labels: np.ndarray        # 'pass' / 'fail' (intended verdict)
    findings: np.ndarray      # finding slug per case (bootstrap cluster)
    answerable: np.ndarray    # bool: final answerability label == 'yes'
    benchmark: np.ndarray     # benchmark per case
    verdicts: dict            # model -> np.ndarray of 'pass'/'fail'/'invalid'/None (None = no response)
    meta: dict = field(default_factory=dict)
    stratum: np.ndarray = None  # stratum per case (cases.jsonl), e.g. 'correct-accepted-control'; None if unknown

    def subset(self, mask):
        mask = np.asarray(mask, bool)
        return Dataset([c for c, k in zip(self.case_ids, mask) if k], self.labels[mask], self.findings[mask],
                       self.answerable[mask], self.benchmark[mask],
                       {m: v[mask] for m, v in self.verdicts.items()}, dict(self.meta),
                       None if self.stratum is None else self.stratum[mask])

    def answered(self, models):
        """Cases where every given model has a response (ok record; invalid counts as answered)."""
        return np.all([np.array([x is not None for x in self.verdicts[m]], bool) for m in models], axis=0)

    def errors(self, model, invalid="error"):
        """Error indicator per case: 1 error, 0 correct, nan unavailable.
        invalid='error' (primary): invalid counts as an error. invalid='exclude': invalid -> nan."""
        v = self.verdicts[model]
        out = np.full(len(v), np.nan)
        for i, (x, lab) in enumerate(zip(v, self.labels)):
            if x is None:
                continue
            if x == "invalid":
                out[i] = 1.0 if invalid == "error" else np.nan
            else:
                out[i] = float(x != lab)
        return out

    def with_substitutions(self, model, subs):
        """Copy with some of a model's verdicts replaced ({case_id: verdict}); for the 32k re-run."""
        v = self.verdicts[model].copy()
        pos = {c: i for i, c in enumerate(self.case_ids)}
        for c, x in subs.items():
            v[pos[c]] = x
        return Dataset(self.case_ids, self.labels, self.findings, self.answerable, self.benchmark,
                       {**self.verdicts, model: v}, dict(self.meta), self.stratum)


def verdicts_from_records(records, models, case_ids, expected_prompt_hash, settings_hashes, replicate=1):
    """Final verdict per (model, case) from runner records, keeping only records that match the
    case's current prompt hash, the model's settings hash and the replicate index. An 'ok' record
    gives its parsed verdict; over_context and missing give None. Error-only cases give None.
    Two 'ok' records for the same (model, case) at the same hashes and replicate are refused (the
    runner never writes them; resolving them silently would pick a verdict arbitrarily)."""
    out = {m: np.array([None] * len(case_ids), dtype=object) for m in models}
    pos = {c: i for i, c in enumerate(case_ids)}
    seen = set()
    for r in records:
        m, c = r["model"], r["case_id"]
        if m not in out or c not in pos:
            continue
        if r.get("prompt_hash") != expected_prompt_hash[c] or r.get("settings_hash") != settings_hashes[m]:
            continue
        if r.get("replicate", 1) != replicate or r["status"] != "ok":
            continue
        assert r["parsed"] in VERDICTS, r["parsed"]
        if (m, c) in seen:
            raise ValueError(f"duplicate ok records for {m} / {c} (replicate {replicate})")
        seen.add((m, c))
        out[m][pos[c]] = r["parsed"]
    return out


def raw_hashes(results_dir=None):
    """sha256 of every results/raw*.jsonl, by file name."""
    import glob
    import hashlib
    d = results_dir or RESULTS
    return {os.path.basename(p): hashlib.sha256(open(p, "rb").read()).hexdigest()
            for p in sorted(glob.glob(os.path.join(d, "raw*.jsonl")))}


def manifest_at_tag():
    """Bytes of results/raw_manifest.json at the frozen commit. The tag is resolved by its full name
    (refs/tags/data-frozen-v1, so a ref refs/data-frozen-v1 cannot shadow it) and must point to FROZEN_COMMIT;
    the blob is read from that commit by SHA and must have FROZEN_MANIFEST_SHA256 (review-3)."""
    import hashlib
    import subprocess
    git = lambda *a: subprocess.run(["git", "-C", ROOT, *a], capture_output=True)
    r = git("rev-parse", "--verify", "--quiet", FROZEN_REF + "^{commit}")
    got = r.stdout.decode().strip()
    if r.returncode != 0 or got != FROZEN_COMMIT:
        raise PermissionError(f"{FROZEN_REF} resolves to {got or 'nothing'}, not the pinned {FROZEN_COMMIT}")
    r = git("show", f"{FROZEN_COMMIT}:results/raw_manifest.json")
    if r.returncode != 0:
        raise PermissionError(f"cannot read results/raw_manifest.json at {FROZEN_COMMIT}: {r.stderr.decode().strip()}")
    if hashlib.sha256(r.stdout).hexdigest() != FROZEN_MANIFEST_SHA256:
        raise PermissionError(f"results/raw_manifest.json at {FROZEN_COMMIT} does not have the pinned sha256")
    return r.stdout


def check_raw_manifest(results_dir=None, manifest=None):
    """Refuse to analyse unless the manifest is byte-identical to its blob at the data-frozen tag (review-2 #2),
    every results/raw*.jsonl matches it, and it lists exactly the raw files present (none added, none missing).
    Returns the manifest's {file name: sha256}."""
    manifest = manifest or RAW_MANIFEST
    if not os.path.exists(manifest):
        raise PermissionError(f"no raw-results manifest ({os.path.basename(manifest)}): commit it after the last model call")
    with open(manifest, "rb") as fh:
        blob = fh.read()
    if blob != manifest_at_tag():
        raise PermissionError(f"{os.path.basename(manifest)} differs from its blob at tag {FROZEN_TAG}")
    want = json.loads(blob)["sha256"]
    got = raw_hashes(results_dir)
    bad = sorted(set(want) ^ set(got)) + sorted(k for k in set(want) & set(got) if want[k] != got[k])
    if bad:
        raise PermissionError(f"raw results differ from the manifest: {bad}")
    return want


def read_raw_verified(path, want, results_dir=None):
    """Records of one raw file, refusing any path the manifest does not list (it must be results/<listed name>).
    The bytes are hashed and parsed from a single open, so the file read is the file checked (review-2 #2)."""
    import hashlib
    d = results_dir or RESULTS
    rp = os.path.realpath(path)
    name = os.path.basename(rp)
    if name not in want or rp != os.path.realpath(os.path.join(d, name)):
        raise PermissionError(f"raw path not listed in the manifest: {path}")
    with open(rp, "rb") as fh:
        b = fh.read()
    if hashlib.sha256(b).hexdigest() != want[name]:
        raise PermissionError(f"raw results differ from the manifest: {name} (as read)")
    return [json.loads(l) for l in b.decode().splitlines() if l.strip()]


def check_answerability_hash(path=None, meta=None):
    """The frozen answerability labels must match the sha256 recorded when they were frozen."""
    import hashlib
    path, meta = path or ANSWERABILITY, meta or ANSWERABILITY_META
    want = json.load(open(meta))["sha256"]
    got = hashlib.sha256(open(path, "rb").read()).hexdigest()
    if got != want:
        raise ValueError(f"{os.path.basename(path)} sha256 {got[:12]}… does not match the frozen {want[:12]}… in {os.path.basename(meta)}")


def load_real(benchmarks=("bfcl",), raw=None, replicate=1, max_tokens=None, models=None):
    """Real dataset. Refused unless the approval file exists (see module docstring)."""
    if not os.path.exists(APPROVAL):
        raise PermissionError("real data not approved: create analysis/APPROVED_REAL_RUN after the analysis review")
    want = check_raw_manifest()
    import sys
    sys.path.insert(0, ROOT)
    from auditors.prompt import prompt_hash, render
    from auditors.run import load_config, select_cases, settings_hash
    cfg = load_config()
    if max_tokens:
        cfg = {n: {**m, "max_tokens": max_tokens} for n, m in cfg.items()}
    models = models or list(cfg)
    cases = [c for b in benchmarks for c in select_cases(b)]
    cases = [c for c in cases if c["label"] in ("pass", "fail")]
    check_answerability_hash()
    ans = {r["case_id"]: r["final_label"] for r in map(json.loads, open(ANSWERABILITY))}
    # review-2 #1 / review-1 #1: a case with no answerability label is refused, never silently not answerable
    unlabelled = {}
    for c in cases:
        if c["case_id"] not in ans:
            unlabelled.setdefault(c["benchmark"], []).append(c["case_id"])
    if unlabelled:
        raise ValueError("cases with no answerability label (refusing to treat them as not answerable): "
                         + "; ".join(f"{b}: {len(v)}" for b, v in sorted(unlabelled.items())))
    ids = [c["case_id"] for c in cases]
    raw = raw or os.path.join(RESULTS, "raw.jsonl")
    recs = read_raw_verified(raw, want)
    v = verdicts_from_records(recs, models, ids, {c["case_id"]: prompt_hash(render(c)) for c in cases},
                              {m: settings_hash(cfg[m]) for m in models}, replicate)
    return Dataset(ids, np.array([c["label"] for c in cases]), np.array([c["finding_slug"] for c in cases]),
                   np.array([ans.get(c["case_id"]) == "yes" for c in cases]), np.array([c["benchmark"] for c in cases]),
                   v, {"source": "real", "raw": raw, "replicate": replicate},
                   np.array([c["stratum"] for c in cases]))
