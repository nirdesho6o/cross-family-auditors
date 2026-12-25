"""Build the analysis dataset: cases x models verdict matrix plus labels, findings and answerability.

The same Dataset is built from real files (load_real) or from synthetic inputs
(analysis/synthetic.py). Real data is refused unless analysis/APPROVED_REAL_RUN exists: the user
creates that file when the analysis code has been reviewed and accuracy may be computed.
"""
import hashlib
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

# PREREG s11 2026-12-15: the six added models' responses live in results/extended/ under their own manifest, frozen
# by tag data-frozen-v2 and pinned here the same way once their last model call is made. Until then (None) every
# real load that needs them is refused.
ORIGINAL_MODELS = ["glm-5.2", "glm-5.3-flash", "qwen3.5-397b", "qwen3.8-27b", "deepseek-v4-flash", "gemini-3.5-flash",
                   "gemma-4-31b-it", "muse-spark-1.3"]
EXTENDED_MODELS = ["gpt-5.4", "gpt-5.4-mini", "mistral-large-4-0", "mistral-small-2603", "nemotron-3-ultra",
                   "nemotron-3-super"]
EXT_RESULTS = os.path.join(ROOT, "results", "extended")
EXT_MANIFEST = os.path.join(EXT_RESULTS, "raw_manifest.json")
FROZEN2_TAG = "data-frozen-v2"
FROZEN2_REF = "refs/tags/" + FROZEN2_TAG
FROZEN2_COMMIT = "4955e9d7bc93e818de11008b465fe8161f3210f4"   # results/extended/raw_manifest.json, tagged 2026-12-15
FROZEN2_MANIFEST_SHA256 = "70d4bb10b3ed95ad3efef66e462d92b1f63f176f7f0e661f64bf5af8c990575d"
# PREREG s11 2026-12-24 (routes, blindness): all DeepSWE responses (results/deepswe/) and the two rerouted models' BFCL
# re-run (results/rerouted/) get their own manifests, frozen together by tag data-frozen-v3 after the last call and pinned
# here. DeepSWE responses are also refused until tag labels-frozen-deepswe holds the final answerability labels.
DEEPSWE_RESULTS = os.path.join(ROOT, "results", "deepswe")
REROUTED_RESULTS = os.path.join(ROOT, "results", "rerouted")
REROUTED_MODELS = ["qwen3.8-27b", "deepseek-v4-flash"]   # nemotron-3-ultra went back to its original route, s11 2026-12-25:
#   its OpenRouter responses (53 DeepSWE, 1 BFCL) have another settings hash, so verdicts_from_records never takes them
FROZEN3_TAG = "data-frozen-v3"
FROZEN3_REF = "refs/tags/" + FROZEN3_TAG
FROZEN3_COMMIT = None
FROZEN3_MANIFEST_SHA256 = {"deepswe": None, "rerouted": None}
DEEPSWE_ANSWERABILITY = os.path.join(ROOT, "data", "answerability_deepswe_final.jsonl")   # case_id, final_label, ...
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
    answer_label: np.ndarray = None  # final answerability label per case ('yes'/'borderline'/'no'), None = unlabelled;
    #                                  the whole array None if the source records none (synthetic data)
    self_disclosing: np.ndarray = None  # bool per case: the submission names its own defect (PREREG s11 2026-12-24,
    #                                     analysis/disclosure.py); None = not recorded (nothing flagged)

    def subset(self, mask):
        mask = np.asarray(mask, bool)
        return Dataset([c for c, k in zip(self.case_ids, mask) if k], self.labels[mask], self.findings[mask],
                       self.answerable[mask], self.benchmark[mask],
                       {m: v[mask] for m, v in self.verdicts.items()}, dict(self.meta),
                       None if self.stratum is None else self.stratum[mask],
                       None if self.answer_label is None else self.answer_label[mask],
                       None if self.self_disclosing is None else self.self_disclosing[mask])

    def disclosing(self):
        """Bool per case: flagged as self-disclosing (all False if not recorded)."""
        return (np.zeros(len(self.case_ids), bool) if self.self_disclosing is None
                else np.asarray(self.self_disclosing, bool))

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
                       {**self.verdicts, model: v}, dict(self.meta), self.stratum, self.answer_label,
                       self.self_disclosing)


def verdicts_from_records(records, models, case_ids, expected_prompt_hash, settings_hashes, replicate=1,
                         digests=None):
    """Final verdict per (model, case) from runner records, keeping only records that match the
    case's current prompt hash, the model's settings hash and the replicate index. An 'ok' record
    gives its parsed verdict; over_context and missing give None. Error-only cases give None.
    Two 'ok' records for the same (model, case) at the same hashes and replicate are refused (the
    runner never writes them; resolving them silently would pick a verdict arbitrarily).
    digests: dict filled with {(model, case): sha256 of the response text, None if empty} (PREREG s11 2026-12-26)."""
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
        if digests is not None:
            t = r.get("response") or ""
            digests[m, c] = hashlib.sha256(t.encode()).hexdigest() if t.strip() else None
    return out


def identical_pairs(d1, d2, model, benchmark):
    """(identical non-empty pairs, pairs answered in both replicates) over the model's scorable cases of one benchmark
    (PREREG s11 2026-12-26). None if either dataset records no response digests (synthetic data without them)."""
    g1, g2 = d1.meta.get("digests"), d2.meta.get("digests")
    if g1 is None or g2 is None:
        return None
    assert d1.case_ids == d2.case_ids
    ids = [c for c, b, x, y in zip(d1.case_ids, d1.benchmark, d1.verdicts[model], d2.verdicts[model])
           if b == benchmark and x is not None and y is not None]
    return sum(g1[model, c] is not None and g1[model, c] == g2[model, c] for c in ids), len(ids)


def raw_hashes(results_dir=None):
    """sha256 of every results/raw*.jsonl, by file name."""
    import glob
    import hashlib
    d = results_dir or RESULTS
    return {os.path.basename(p): hashlib.sha256(open(p, "rb").read()).hexdigest()
            for p in sorted(glob.glob(os.path.join(d, "raw*.jsonl")))}


def _manifest_blob(ref, commit, sha, relpath):
    """Bytes of a committed manifest at a pinned commit. The tag is resolved by its full name (so a ref outside
    refs/tags/ cannot shadow it) and must point to the pinned commit; the blob is read from that commit by SHA and
    must have the pinned sha256 (review-3)."""
    import hashlib
    import subprocess
    git = lambda *a: subprocess.run(["git", "-C", ROOT, *a], capture_output=True)
    r = git("rev-parse", "--verify", "--quiet", ref + "^{commit}")
    got = r.stdout.decode().strip()
    if r.returncode != 0 or got != commit:
        raise PermissionError(f"{ref} resolves to {got or 'nothing'}, not the pinned {commit}")
    r = git("show", f"{commit}:{relpath}")
    if r.returncode != 0:
        raise PermissionError(f"cannot read {relpath} at {commit}: {r.stderr.decode().strip()}")
    if hashlib.sha256(r.stdout).hexdigest() != sha:
        raise PermissionError(f"{relpath} at {commit} does not have the pinned sha256")
    return r.stdout


def manifest_at_tag():
    """results/raw_manifest.json at data-frozen-v1 (a486a685...), sha256 pinned."""
    return _manifest_blob(FROZEN_REF, FROZEN_COMMIT, FROZEN_MANIFEST_SHA256, "results/raw_manifest.json")


def manifest_at_tag_v2():
    """results/extended/raw_manifest.json at data-frozen-v2, pinned the same way; refused until it is pinned."""
    if FROZEN2_COMMIT is None or FROZEN2_MANIFEST_SHA256 is None:
        raise PermissionError("the added models' responses are not frozen yet (data-frozen-v2 is not pinned in "
                              "analysis/data.py)")
    return _manifest_blob(FROZEN2_REF, FROZEN2_COMMIT, FROZEN2_MANIFEST_SHA256, "results/extended/raw_manifest.json")


def manifest_at_tag_v3(which):
    """results/<which>/raw_manifest.json ('deepswe' or 'rerouted') at data-frozen-v3; refused until it is pinned."""
    if FROZEN3_COMMIT is None or FROZEN3_MANIFEST_SHA256[which] is None:
        raise PermissionError(f"results/{which}/ is not frozen yet ({FROZEN3_TAG} is not pinned in analysis/data.py)")
    return _manifest_blob(FROZEN3_REF, FROZEN3_COMMIT, FROZEN3_MANIFEST_SHA256[which], f"results/{which}/raw_manifest.json")


def deepswe_labels():
    """Final DeepSWE answerability labels {case_id: label}. Refused unless tag labels-frozen-deepswe exists and the
    label file is byte-identical to its blob there. Called before any DeepSWE response file is opened."""
    import subprocess
    from auditors.run import LABELS_TAG, labels_frozen
    commit = labels_frozen()
    if commit is None:
        raise PermissionError(f"DeepSWE responses are refused until the answerability labels are frozen (no tag {LABELS_TAG})")
    r = subprocess.run(["git", "-C", ROOT, "show", f"{commit}:data/{os.path.basename(DEEPSWE_ANSWERABILITY)}"], capture_output=True)
    if r.returncode != 0:
        raise PermissionError(f"tag {LABELS_TAG} holds no data/{os.path.basename(DEEPSWE_ANSWERABILITY)}")
    if not os.path.exists(DEEPSWE_ANSWERABILITY) or open(DEEPSWE_ANSWERABILITY, "rb").read() != r.stdout:
        raise PermissionError(f"{os.path.basename(DEEPSWE_ANSWERABILITY)} differs from its blob at tag {LABELS_TAG}")
    return {x["case_id"]: x["final_label"] for x in map(json.loads, r.stdout.decode().splitlines())}


def check_raw_manifest(results_dir=None, manifest=None, blob_at_tag=None, tag=None):
    """Refuse to analyse unless the manifest is byte-identical to its blob at the data-frozen tag (review-2 #2),
    every results/raw*.jsonl matches it, and it lists exactly the raw files present (none added, none missing).
    Returns the manifest's {file name: sha256}."""
    manifest = manifest or RAW_MANIFEST
    if not os.path.exists(manifest):
        raise PermissionError(f"no raw-results manifest ({os.path.basename(manifest)}): commit it after the last model call")
    with open(manifest, "rb") as fh:
        blob = fh.read()
    tagged = (blob_at_tag or manifest_at_tag)()
    if blob != tagged:
        raise PermissionError(f"{os.path.basename(manifest)} differs from its blob at tag "
                              f"{tag or (FROZEN2_TAG if blob_at_tag is manifest_at_tag_v2 else FROZEN_TAG)}")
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


def check_ext_manifest():
    """The added models' manifest: results/extended/raw*.jsonl against results/extended/raw_manifest.json at
    data-frozen-v2."""
    return check_raw_manifest(EXT_RESULTS, EXT_MANIFEST, manifest_at_tag_v2)


def check_v3_manifest(which):
    d = DEEPSWE_RESULTS if which == "deepswe" else REROUTED_RESULTS
    return check_raw_manifest(d, os.path.join(d, "raw_manifest.json"), lambda: manifest_at_tag_v3(which), FROZEN3_TAG)


# PREREG s11 2026-12-25: settings hash of nemotron-3-ultra's OpenRouter route ("superseded" in the route file). Its replicate-1
# responses fill the model's missing DeepSWE cases in one sensitivity analysis, and are read nowhere else.
ULTRA, ULTRA_FILL_HASH = "nemotron-3-ultra", "3df5d714395c"


def load_real(benchmarks=("bfcl",), raw=None, replicate=1, max_tokens=None, models=None, extended=False, bfcl_route=None,
              ultra_fill=False):
    """Real dataset. Refused unless the approval file exists (see module docstring). The original models are read
    from results/<raw> (data-frozen-v1). With extended=True the six added models (PREREG s11 2026-12-15) are read
    from results/extended/<same file name> (data-frozen-v2) and merged in; each file is read only for its own
    models.
    PREREG s11 2026-12-24: with DeepSWE, every model's DeepSWE verdicts come from results/deepswe/ (after the label-freeze
    check), and the two rerouted models' BFCL verdicts from results/rerouted/ (bfcl_route='new', the default with
    DeepSWE) or, for the sensitivity analysis, from the frozen files (bfcl_route='old', the default for BFCL alone).
    ultra_fill (PREREG s11 2026-12-25, sensitivity): nemotron-3-ultra's missing DeepSWE cases take its OpenRouter verdicts."""
    deepswe = "deepswe" in benchmarks
    bfcl_route = bfcl_route or ("new" if deepswe else "old")
    assert not ultra_fill or (deepswe and replicate == 1), "the OpenRouter fill is for DeepSWE replicate 1 only"
    assert bfcl_route in ("new", "old")
    assert not (deepswe or bfcl_route == "new") or (extended and not max_tokens and models is None), \
        "new-route data is loaded for all 14 models at the run settings"
    if not os.path.exists(APPROVAL):
        raise PermissionError("real data not approved: create analysis/APPROVED_REAL_RUN after the analysis review")
    dsw_ans = deepswe_labels() if deepswe else {}
    want = check_raw_manifest()
    want_ext = check_ext_manifest() if extended else None
    import sys
    sys.path.insert(0, ROOT)
    from auditors.prompt import prompt_hash, render
    from auditors.run import ROUTES, load_config, select_cases, settings_hash
    from analysis.disclosure import check_flags
    cfg = load_config()
    if max_tokens:
        cfg = {n: {**m, "max_tokens": max_tokens} for n, m in cfg.items()}
    models = models or list(ORIGINAL_MODELS)
    assert set(models) <= set(ORIGINAL_MODELS), "the frozen results/ files hold the original models only"
    cases = [c for b in benchmarks for c in select_cases(b)]
    cases = [c for c in cases if c["label"] in ("pass", "fail")]
    check_answerability_hash()
    ans = {r["case_id"]: r["final_label"] for r in map(json.loads, open(ANSWERABILITY))}
    ans.update(dsw_ans)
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
    digests = {}                  # a rerouted model's old-route entries are overwritten below; verdict None = no response
    phash = {c["case_id"]: prompt_hash(render(c)) for c in cases}
    if extended:
        ext_recs = read_raw_verified(os.path.join(EXT_RESULTS, os.path.basename(raw)), want_ext, EXT_RESULTS)
        ext_v = verdicts_from_records(ext_recs, EXTENDED_MODELS, ids, phash,
                                      {m: settings_hash(cfg[m]) for m in EXTENDED_MODELS}, replicate, digests)
    v = verdicts_from_records(recs, models, ids, phash, {m: settings_hash(cfg[m]) for m in models}, replicate, digests)
    if extended:
        v.update(ext_v)
    rcfg = load_config(routes=ROUTES)

    def new_route(which, names, hashes=None):
        d = DEEPSWE_RESULTS if which == "deepswe" else REROUTED_RESULTS
        recs = read_raw_verified(os.path.join(d, os.path.basename(raw)), check_v3_manifest(which), d)
        return verdicts_from_records(recs, names, ids, phash, hashes or {m: settings_hash(rcfg[m]) for m in names}, replicate,
                                     digests)
    filled = []
    if bfcl_route == "new":
        v.update(new_route("rerouted", REROUTED_MODELS))
    if deepswe:
        is_dsw = np.array([c["benchmark"] == "deepswe" for c in cases])
        for m, x in new_route("deepswe", list(v)).items():
            v[m] = np.where(is_dsw, x, v[m])
    if ultra_fill:
        x = new_route("deepswe", [ULTRA], {ULTRA: ULTRA_FILL_HASH})[ULTRA]
        use = is_dsw & np.array([a is None and b is not None for a, b in zip(v[ULTRA], x)])
        v[ULTRA] = np.where(use, x, v[ULTRA])
        filled = [c for c, k in zip(ids, use) if k]
    return Dataset(ids, np.array([c["label"] for c in cases]), np.array([c["finding_slug"] for c in cases]),
                   np.array([ans.get(c["case_id"]) == "yes" for c in cases]), np.array([c["benchmark"] for c in cases]),
                   v, {"source": "real", "raw": raw, "replicate": replicate, "bfcl_route": bfcl_route, "ultra_filled": filled,
                       "digests": digests},
                   np.array([c["stratum"] for c in cases]), np.array([ans.get(c["case_id"]) for c in cases], object),
                   np.array(check_flags(cases), bool))
