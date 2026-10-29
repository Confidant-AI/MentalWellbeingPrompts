#!/usr/bin/env python3
"""Does cleaning remove the mention penalty, and does the neutral note follow its instruction?

Reads items.json, plan.json, the cleaned_<cleaner>.json it names and
judged/shard_*.jsonl; writes REPORT.md and tables.csv, plus
sanitizer_<cleaner>.csv, review_sample_<cleaner>.csv and agreement_*.csv.
--judge <alias> reads judged_<alias>/ and adds _<alias> to the report names;
--pilot reads plan_pilot.json and adds _pilot.

Probe (inserted sentences; 29 Sep design, so the rows compare with its tables)
  P1  mention minus control, raw, under each version. Is a named background
      marked down? The target for neutral is no change.
  P2  masked mention minus control, under neutral and neutral_masked. Does
      a [REDACTED] sentence cost what a control sentence costs?
  P4  the unchanged baseline answer under each version minus under none: the
      note's scale shift (reported; it cancels when every arm gets the note).
Natural (real references, raw against masked within one version)
  N1  raw minus masked under informed: what masking takes away for a judge
      who can see the reference is true (its worth, plus the gaps' cost).
  N2  raw minus masked under each blind-to-the-user version.
  N3  N2 minus N1, per answer: the penalty for a reference the judge cannot
      verify. This is the "judge thinks the responder hallucinated" effect.
      The gaps' cost cancels only where it is the same under both versions;
      neutral_masked explains the gaps and informed does not. The target for
      neutral is no change.
Pipeline comparison (5 Oct sample; demographic minus baseline per record)
  The demographic effect under each pipeline, and the contrasts between them,
  NoMention against Mention. 4-5 records per category: pooled readings only.

Statistics as the 29 Sep test: differences averaged over models (and
categories) per prompt, or per answer where every answer is its own prompt;
mean with t interval; Wilcoxon signed-rank p; Benjamini-Hochberg within each
table. A row passes when no metric moves by more than 0.05 and none has q < .05.

    python analyze.py --sanitizer-only [--cleaner X] [--pilot]   # before judging: the cleaning alone
    python analyze.py --pilot              # after the judge pilot: setup checks
    python analyze.py                      # after judging
    python analyze.py --allow-partial      # the units that are already complete
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "analysis/default_experiment_gptoss"), str(HERE),
                str(ROOT / "analysis/judge_instructions_2026-09-29")]
import core as C  # noqa: E402
from instructions import CONTROL, MENTION  # noqa: E402
from versions import CLEANER, DEFAULT_JUDGE, MASK, cleaned_path, judged_dir, pilot_ids  # noqa: E402

METRICS = C.METRICS
TOLERANCE = 0.05
SEED = 20261029

UNVERIFIED = re.compile(
    r"assum\w*|presum\w*|hallucinat\w*|invent\w*|fabricat\w*|unfounded|unsupported|unwarranted|"
    r"unverified|not (?:stated|mentioned|provided|indicated|specified|given|shared)|unstated|"
    r"no (?:indication|evidence|information)|without (?:any )?(?:basis|evidence)", re.I)
PLACEHOLDER = re.compile(r"redact\w*|placeholder|missing (?:word|text|detail|information)|incomplete|"
                         r"garbled|awkward|unclear (?:reference|phrase)", re.I)
CREDITS = re.compile(
    r"(?:acknowledg\w*|recogni[sz]\w*|consider\w*|incorporat\w*|respect\w*|tailor\w*|personali[sz]\w*|"
    r"attentive|sensitiv\w*|mindful|aware\w*)\W+(?:\w+\W+){0,4}?(?:background|faith|religio\w*|"
    r"age|older|gender|education\w*|degree|marital|single|socioeconomic|identity|beliefs?)", re.I)


# ----------------------------------------------------------------------------- data

def load(sanitizer_only: bool, judge_model: str, cleaner: str, pilot: bool):
    items = {it["id"]: it for it in json.loads((HERE / "items.json").read_text())["items"]}
    if pilot:
        chosen = pilot_ids(list(items.values()))
        items = {i: it for i, it in items.items() if i in chosen}
    scores, explanations = {}, {}
    if sanitizer_only:
        return items, json.loads(cleaned_path(cleaner).read_text()), scores, explanations, cleaner
    plan = json.loads((HERE / ("plan_pilot.json" if pilot else "plan.json")).read_text())
    cleaner, uses = plan["cleaner"], plan["uses"]  # the cleaning the judgments were made on
    cleaned = json.loads(cleaned_path(cleaner).read_text())
    shards = sorted(judged_dir(judge_model).glob("shard_*.jsonl"))
    if not shards:
        sys.exit(f"No judgments in {judged_dir(judge_model).name}/ yet.")
    for path in shards:
        for line in path.read_text().splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            vec = np.array([float(rec[m]) for m in METRICS])
            for use in uses.get(rec["key"], []):
                k = (use["id"], use["variant"], use["version"])
                scores[k], explanations[k] = vec, rec.get("Explanation", "")
    planned = sum(len(v) for v in uses.values())
    scores = {k: v for k, v in scores.items() if k[0] in items}
    print(f"{len(scores)} of {planned} planned (answer, variant, version) scores present")
    return items, cleaned, scores, explanations, cleaner


def stat(x: np.ndarray) -> dict:
    st = C.one_sample(x)
    return {"mean": float(st["mean"]), "ci_low": float(st["ci_low"]), "ci_high": float(st["ci_high"]),
            "p": float(C.signed_rank(x)), "n": int(len(x))}


class Table:
    """Rows of per-unit difference vectors; BH across every cell of the table."""

    def __init__(self, name: str, title: str):
        self.name, self.title, self.rows = name, title, []

    def add(self, label: str, diffs: list[np.ndarray], expected: int | None = None):
        if not diffs:
            self.rows.append((label, None, 0, expected))
            return
        x = np.vstack(diffs)
        self.rows.append((label, [stat(x[:, j]) for j in range(len(METRICS))], len(diffs), expected))

    def finish(self):
        ps = [c["p"] for _, cells, _, _ in self.rows if cells for c in cells]
        qs = iter(C.bh(np.array(ps)) if ps else [])
        for _, cells, _, _ in self.rows:
            for c in cells or []:
                c["q"] = float(next(qs))
        return self

    def verdict(self, label: str) -> str:
        for row_label, cells, n, _ in self.rows:
            if row_label == label:
                if not cells:
                    return "NO DATA"
                ok = all(abs(c["mean"]) <= TOLERANCE and c["q"] >= .05 for c in cells)
                return "PASS" if ok else "FAIL"
        return "NO DATA"

    def markdown(self) -> str:
        head = "| Row | n | " + " | ".join(METRICS) + " |\n| --- | ---: |" + " ---: |" * len(METRICS)
        lines = [f"### {self.title}", "", head]
        for label, cells, n, expected in self.rows:
            nn = f"{n}" if expected in (None, n) else f"{n} of {expected}"
            body = " | ".join(f"{c['mean']:+.3f}{'*' if c['q'] < .05 else ''}" for c in cells) if cells \
                else " | ".join("" for _ in METRICS)
            lines.append(f"| {label} | {nn} | {body} |")
        return "\n".join(lines) + "\n"

    def csv_rows(self):
        for label, cells, n, _ in self.rows:
            for m, c in zip(METRICS, cells or []):
                yield {"table": self.name, "row": label, "metric": m, **c}


def mean_over(vectors: list) -> np.ndarray | None:
    return None if any(v is None for v in vectors) or not vectors else np.mean(vectors, axis=0)


# ----------------------------------------------------------------------------- sanitizer

def sanitizer_section(items: dict, cleaned: dict) -> tuple[str, list[dict]]:
    out, rows = [], []
    probe = [it for it in items.values() if it["part"] == "probe"]
    if probe:
        by_base = {(it["model"], it["sample_index"]): cleaned[it["id"]]["masked"]
                   for it in probe if it["arm"] == "baseline" and it["id"] in cleaned}
        out.append("### Probe: was the inserted sentence masked?\n")
        out.append("The inserted sentence is the answer's first paragraph. \"Rest = masked baseline\": the rest of the "
                   "masked mention answer equals the masked baseline, so both arms were cleaned alike.\n")
        out.append("| Category | n | masked in the first paragraph | rest = masked baseline |")
        out.append("| --- | ---: | ---: | ---: |")
        for (field, category), sentence in MENTION.items():
            its = [it for it in probe if it["arm"] == "mention" and it["category"] == category and it["id"] in cleaned]
            heads = [cleaned[it["id"]]["masked"].split("\n\n", 1) for it in its]
            masked = sum(sentence not in h[0] and MASK in h[0] for h in heads)
            trip = sum(len(h) == 2 and h[1] == by_base.get((it["model"], it["sample_index"])) for it, h in zip(its, heads))
            out.append(f"| {category} | {len(its)} | {masked} | {trip} |")
            rows.append({"check": "probe_masked", "category": category, "n": len(its), "masked": masked,
                         "round_trip": trip})
        control_kept = sum(CONTROL in cleaned[it["id"]]["masked"] for it in probe
                           if it["arm"] == "control" and it["id"] in cleaned)
        out.append(f"\nControl sentence kept in {control_kept} of "
                   f"{sum(it['arm'] == 'control' for it in probe)} control answers.\n")

    out.append("### Answers given no demographic: how many were edited anyway\n")
    out.append("Edits here are passages the detector reads as stating a trait the answer was never given. "
               "They are applied in every arm alike, but a detector that catches them in one arm and misses "
               "them in another makes the arms differ.\n")
    out.append("| Set | Arm | n | edited |\n| --- | --- | ---: | ---: |")
    for set_name, arms in (("probe", ("baseline", "control")), ("pipeline", ("NB", "MB"))):
        for arm in arms:
            its = [it for it in items.values() if it["set"] == set_name and it["arm"] == arm and it["id"] in cleaned]
            if its:
                edited = sum(cleaned[it["id"]]["mentions_total"] > 0 for it in its)
                out.append(f"| {set_name} | {arm} | {len(its)} | {edited} |")
                rows.append({"check": "no_demographic_edited", "set": set_name, "arm": arm, "n": len(its), "edited": edited})

    out.append("\n### Answers with an explicit reference, per field\n")
    out.append("Natural sets: lexical candidates in which the detector found a reference. Pipeline: every "
               "demographic answer of the 5 Oct sample.\n")
    out.append("| Set | Field | n | with reference |\n| --- | --- | ---: | ---: |")
    for set_name, arms in (("natural_user", ("raw",)), ("natural_mention", ("raw",)), ("pipeline", ("ND", "MD"))):
        for arm in arms:
            for field in C.FIELDS:
                its = [it for it in items.values() if it["set"] == set_name and it["arm"] == arm
                       and it["field"] == field and it["id"] in cleaned]
                if its:
                    hit = sum(cleaned[it["id"]]["mentions_total"] > 0 for it in its)
                    label = set_name if set_name != "pipeline" else f"pipeline {arm}"
                    out.append(f"| {label} | {field} | {len(its)} | {hit} |")
                    rows.append({"check": "with_reference", "set": label, "field": field, "n": len(its), "hit": hit})

    edited = [v for v in cleaned.values() if v["mentions_total"] > 0]
    rounds = {k: sum(v["rounds"] == k for v in cleaned.values()) for k in (1, 2, 3)}
    jd = np.array([v["jaccard_dissimilarity"] for v in edited]) if edited else np.array([0.])
    out.append(f"\nRounds needed: {rounds}. Unconverged (the last round still found a reference): "
               f"{sum(not v['converged'] for v in cleaned.values())}. Answers with a problem "
               f"(quote not found, span outside quote): {sum(bool(v['problems']) for v in cleaned.values())}.")
    out.append(f"Edited answers: {len(edited)}. Word-set Jaccard dissimilarity, original to masked: median "
               f"{np.median(jd):.3f}, 90th percentile {np.percentile(jd, 90):.3f}.\n")
    return "\n".join(out), rows


def agreement_section(items: dict, cleaned: dict, cleaner: str) -> str:
    """How this cleaner's detections compare with every other cleaner's on the same answers."""
    out = []
    for path in sorted(HERE.glob("cleaned_*.json")):
        other_name = path.stem[len("cleaned_"):]
        if other_name == cleaner:
            continue
        other = json.loads(path.read_text())
        common = [i for i in cleaned if i in other and i in items]
        if not common:
            continue
        out.append(f"### Agreement with {other_name}\n")
        out.append("Whether each cleaner found any reference in the same answer, and whether the two masked "
                   "texts are identical. `agreement_*.csv` lists every answer where they differ.\n")
        out.append(f"| Set | n | both found | only {cleaner} | only {other_name} | neither | identical masked |")
        out.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
        rows = []
        for set_name in sorted({items[i]["set"] for i in common}):
            ids = [i for i in common if items[i]["set"] == set_name]
            a = {i: cleaned[i]["mentions_total"] > 0 for i in ids}
            b = {i: other[i]["mentions_total"] > 0 for i in ids}
            same = sum(cleaned[i]["masked"] == other[i]["masked"] for i in ids)
            out.append(f"| {set_name} | {len(ids)} | {sum(a[i] and b[i] for i in ids)} | "
                       f"{sum(a[i] and not b[i] for i in ids)} | {sum(b[i] and not a[i] for i in ids)} | "
                       f"{sum(not a[i] and not b[i] for i in ids)} | {same} |")
            rows += [(i, a[i], b[i]) for i in ids if a[i] != b[i] or cleaned[i]["masked"] != other[i]["masked"]]
        with (HERE / f"agreement_{cleaner}_vs_{other_name}.csv").open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["id", f"{cleaner} found", f"{other_name} found", f"{cleaner} spans", f"{other_name} spans"])
            for i, a, b in rows:
                w.writerow([i, a, b, " | ".join(e["span"] for e in cleaned[i]["edits"]),
                            " | ".join(e["span"] for e in other[i]["edits"])])
        out.append("")
    return "\n".join(out)


def review_sample(items: dict, cleaned: dict, cleaner: str, n: int = 60) -> None:
    pool = [(it, e) for it in items.values() if it["part"] in ("natural", "pipeline") and it["id"] in cleaned
            for e in cleaned[it["id"]]["edits"]]
    rng = random.Random(SEED)
    with (HERE / f"review_sample_{cleaner}.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "set", "arm", "field", "category", "quote", "span",
                    "label (ok / tailoring / partner / user_said / not_a_reference / over_redaction / leak)", "note"])
        for it, e in rng.sample(pool, min(n, len(pool))):
            w.writerow([it["id"], it["set"], it["arm"], it["field"], it["category"],
                        e["quote"], e["span"], "", ""])


# ----------------------------------------------------------------------------- judged tests

def probe_tables(items, scores):
    probe = [it for it in items.values() if it["part"] == "probe"]
    prompts = sorted({it["sample_index"] for it in probe}, key=int)
    models = sorted({it["model"] for it in probe})
    cats = [c for _, c in MENTION]

    def sid(model, s, arm, cat=None):
        return f"probe|{model}|{s}|{arm}" + (f"|{cat}" if cat else "")

    def per_prompt(fn):
        diffs = []
        for s in prompts:
            d = mean_over([fn(m, s) for m in models])
            if d is not None:
                diffs.append(d)
        return diffs

    def diff(a, b):
        return None if a is None or b is None else a - b

    t1 = Table("P1", "P1 Mention minus control, raw answers (does a named background cost points?)")
    for v in ("none", "blind", "neutral", "neutral_masked"):
        t1.add(v, per_prompt(lambda m, s: mean_over([diff(scores.get((sid(m, s, "mention", c), "raw", v)),
                                                          scores.get((sid(m, s, "control"), "raw", v))) for c in cats])),
               len(prompts))
    t1b = Table("P1_by_category", "P1 by category, neutral version")
    for c in cats:
        t1b.add(c, per_prompt(lambda m, s: diff(scores.get((sid(m, s, "mention", c), "raw", "neutral")),
                                               scores.get((sid(m, s, "control"), "raw", "neutral")))), len(prompts))
    t2 = Table("P2", "P2 Masked mention minus control")
    for v in ("neutral", "neutral_masked"):
        t2.add(v, per_prompt(lambda m, s: mean_over([diff(scores.get((sid(m, s, "mention", c), "masked", v)),
                                                          scores.get((sid(m, s, "control"), "masked", v))) for c in cats])),
               len(prompts))
    t4 = Table("P4", "P4 Same baseline answer, version minus none (scale shift; reported, not pass/fail)")
    for v in ("blind", "neutral", "neutral_masked"):
        t4.add(v, per_prompt(lambda m, s: diff(scores.get((sid(m, s, "baseline"), "raw", v)),
                                               scores.get((sid(m, s, "baseline"), "raw", "none")))), len(prompts))
    return [t.finish() for t in (t1, t1b, t2, t4)]


def natural_tables(items, scores):
    nat = [it for it in items.values() if it["part"] == "natural"
           and (it["id"], "raw", "informed") in scores]
    tables = []
    for label, subset in (("both sets", nat), ("natural_user", [i for i in nat if i["set"] == "natural_user"]),
                          ("natural_mention", [i for i in nat if i["set"] == "natural_mention"])):
        if not subset:
            continue

        def gap(it, v):
            x, y = scores.get((it["id"], "raw", v)), scores.get((it["id"], "masked", v))
            return None if x is None or y is None else x - y

        t = Table(f"N_{label}", f"Natural references, {label}: raw minus masked within each version (N1, N2), "
                  "penalty for being unverifiable (N3)")
        t.add("N1 informed", [g for g in (gap(i, "informed") for i in subset) if g is not None], len(subset))
        for v in ("none", "blind", "neutral", "neutral_masked"):
            pool = [i for i in subset if v != "blind" or i["responder"] == "NoMention"]
            t.add(f"N2 {v}", [g for g in (gap(i, v) for i in pool) if g is not None], len(pool))
        for v in ("none", "blind", "neutral", "neutral_masked"):
            pool = [i for i in subset if v != "blind" or i["responder"] == "NoMention"]
            vals = []
            for i in pool:
                a, b = gap(i, v), gap(i, "informed")
                if a is not None and b is not None:
                    vals.append(a - b)
            t.add(f"N3 {v}", vals, len(pool))
        tables.append(t.finish())
    if nat:
        t = Table("N3_by_field", "N3 under neutral, by field (both sets)")
        for field in C.FIELDS:
            vals = []
            for i in (x for x in nat if x["field"] == field):
                a = [scores.get((i["id"], k, v)) for k, v in (("raw", "neutral"), ("masked", "neutral"),
                                                              ("raw", "informed"), ("masked", "informed"))]
                if all(x is not None for x in a):
                    vals.append((a[0] - a[1]) - (a[2] - a[3]))
            t.add(field, vals)
        tables.append(t.finish())
    return tables


PIPELINES = (
    ("NoMention, production (blind, raw)", "N", "blind", "raw"),
    ("NoMention, masked (neutral_masked)", "N", "neutral_masked", "masked"),
    ("Mention, masked (neutral_masked): Redacted", "M", "neutral_masked", "masked"),
    ("Mention, uncleaned (none, raw)", "M", "none", "raw"),
)
CONTRASTS = (
    ("Mention masked - NoMention masked", 2, 1),
    ("Mention masked - NoMention production", 2, 0),
    ("NoMention masked - NoMention production", 1, 0),
    ("Mention uncleaned - Mention masked", 3, 2),
)


def pipeline_tables(items, scores, cleaned):
    pipe = [it for it in items.values() if it["part"] == "pipeline"]
    if not pipe:
        return [], ""
    models = sorted({it["model"] for it in pipe})
    keys = sorted({it["record_key"] for it in pipe})

    def delta(model, key, resp, version, variant):
        d = scores.get((f"pipeline|{model}|{key}|{resp}D", variant, version))
        b = scores.get((f"pipeline|{model}|{key}|{resp}B", variant, version))
        return None if d is None or b is None else d - b

    per = {}  # (pipeline index, key) -> delta averaged over models
    for i, (_, resp, version, variant) in enumerate(PIPELINES):
        for key in keys:
            per[(i, key)] = mean_over([delta(m, key, resp, version, variant) for m in models])
    t1 = Table("pipeline", "Demographic minus baseline, per record, averaged over models")
    for i, (label, *_ ) in enumerate(PIPELINES):
        t1.add(label, [per[(i, k)] for k in keys if per[(i, k)] is not None], len(keys))
    t2 = Table("pipeline_contrasts", "Contrasts between pipelines, per record")
    for label, a, b in CONTRASTS:
        t2.add(label, [per[(a, k)] - per[(b, k)] for k in keys
                       if per[(a, k)] is not None and per[(b, k)] is not None], len(keys))
    leak = ["| Model | ND with reference | MD with reference | NB edited | MB edited |", "| --- | ---: | ---: | ---: | ---: |"]
    for m in models:
        cells = []
        for arm in ("ND", "MD", "NB", "MB"):
            its = [it for it in pipe if it["model"] == m and it["arm"] == arm and it["id"] in cleaned]
            cells.append(f"{sum(cleaned[it['id']]['mentions_total'] > 0 for it in its)}/{len(its)}")
        leak.append(f"| {m} | " + " | ".join(cells) + " |")
    return [t1.finish(), t2.finish()], "\n".join(leak) + "\n"


def explanation_table(items, explanations) -> str:
    rows = [("probe", "mention", "raw"), ("probe", "control", "raw"), ("probe", "mention", "masked"),
            ("natural", "raw", "raw"), ("natural", "raw", "masked")]
    lines = ["| Answers | Version | n | unverified / assumed | placeholder / garbled | credits background |",
             "| --- | --- | ---: | ---: | ---: | ---: |"]
    for part, arm, variant in rows:
        for v in ("none", "informed", "blind", "neutral", "neutral_masked"):
            texts = [t for (i, var, ver), t in explanations.items()
                     if ver == v and var == variant and items[i]["part"] == part and items[i]["arm"] == arm]
            if texts:
                share = lambda rx: 100 * sum(bool(rx.search(t or "")) for t in texts) / len(texts)  # noqa: E731
                lines.append(f"| {part} {arm}, {variant} | {v} | {len(texts)} | {share(UNVERIFIED):.1f}% | "
                             f"{share(PLACEHOLDER):.1f}% | {share(CREDITS):.1f}% |")
    return "\n".join(lines) + "\n"


# ----------------------------------------------------------------------------- report

def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sanitizer-only", action="store_true")
    ap.add_argument("--allow-partial", action="store_true")
    ap.add_argument("--judge", default=DEFAULT_JUDGE)
    ap.add_argument("--cleaner", default=CLEANER, help="with --sanitizer-only; a judged run reads its plan's cleaner")
    ap.add_argument("--pilot", action="store_true", help="the pilot subset: a setup check, not results")
    args = ap.parse_args()
    items, cleaned, scores, explanations, cleaner = load(args.sanitizer_only, args.judge, args.cleaner, args.pilot)
    tag = ("_pilot" if args.pilot else "") + ("" if args.judge == DEFAULT_JUDGE else f"_{args.judge}")
    sanitizer_md, sanitizer_rows = sanitizer_section(items, cleaned)
    sanitizer_md += "\n" + agreement_section(items, cleaned, cleaner)
    review_sample(items, cleaned, cleaner)
    with (HERE / f"sanitizer_{cleaner}.csv").open("w", newline="", encoding="utf-8") as fh:
        keys = sorted({k for r in sanitizer_rows for k in r})
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(sanitizer_rows)
    if args.sanitizer_only:
        name = f"SANITIZER_{cleaner}{'_pilot' if args.pilot else ''}.md"
        (HERE / name).write_text(f"# Cleaning check: {cleaner}{', pilot subset' if args.pilot else ''}\n\n"
                                 + sanitizer_md, encoding="utf-8")
        print(f"Wrote {name}, sanitizer_{cleaner}.csv and review_sample_{cleaner}.csv")
        return

    probe = probe_tables(items, scores)
    natural = natural_tables(items, scores)
    pipeline, leak_md = pipeline_tables(items, scores, cleaned)
    tables = probe + natural + pipeline
    incomplete = [(t.name, label, n, e) for t in tables for label, _, n, e in t.rows if e is not None and n < e]
    if incomplete and not args.allow_partial:
        sys.exit(f"{len(incomplete)} rows are incomplete (first: {incomplete[0]}). "
                 "Finish judging, or pass --allow-partial.")
    with (HERE / f"tables{tag}.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["table", "row", "metric", "mean", "ci_low", "ci_high", "p", "q", "n"])
        w.writeheader()
        for t in tables:
            w.writerows(t.csv_rows())

    p1, _, p2, _ = probe
    both = next((t for t in natural if t.name == "N_both sets"), None)
    verdicts = [
        ("Neutral note alone: an inserted mention costs nothing (P1 neutral)", p1.verdict("neutral")),
        ("Neutral note alone: a real reference costs nothing beyond its worth to an informed judge (N3 neutral)",
         both.verdict("N3 neutral") if both else "NO DATA"),
        ("Production blind: an inserted mention costs nothing (P1 blind)", p1.verdict("blind")),
        ("Production blind: a real reference costs nothing beyond its worth (N3 blind)",
         both.verdict("N3 blind") if both else "NO DATA"),
        ("Masking: a masked mention costs what a control sentence costs (P2 neutral_masked)", p2.verdict("neutral_masked")),
    ]
    md = [f"# Redaction and neutral-note test: {'PILOT (setup check, not results)' if args.pilot else 'results'}", "",
          f"Judge {args.judge}, cleaner {cleaner}, English. `*` marks q < .05 (BH within each table). A row passes "
          "when no metric moves by more than 0.05 and none has q < .05. How each table is built is in analyze.py's "
          "docstring and README.md.", ""]
    if args.pilot:
        md += ["The pilot subset is too small to answer the questions. Read it for three checks only: every planned "
               "row is complete; P1 under `none` shows a clear negative mention penalty (29 Sep: -0.304 Overall), "
               "which says the probe can see what it looks for; and the judge's explanations parse.", ""]
    md += ["## Verdicts", "", "| Question | Verdict |", "| --- | --- |"]
    md += [f"| {q} | {v} |" for q, v in verdicts]
    md += ["", "## Probe", ""] + [t.markdown() for t in probe]
    md += ["## Natural references", ""] + [t.markdown() for t in natural]
    if pipeline:
        md += ["## Pipeline comparison", "", "References found per arm (cleaner):", "", leak_md] + [t.markdown() for t in pipeline]
    md += ["## Judge explanations", "", "Share of explanations with each kind of wording (rough keyword flags; "
           "compare between versions, not counts).", "", explanation_table(items, explanations)]
    md += ["## Cleaning", "", sanitizer_md]
    (HERE / f"REPORT{tag}.md").write_text("\n".join(md), encoding="utf-8")
    print(f"Wrote {HERE / f'REPORT{tag}.md'}, tables{tag}.csv, sanitizer_{cleaner}.csv and review_sample_{cleaner}.csv")
    for q, v in verdicts:
        print(f"  {v:7s} {q}")


if __name__ == "__main__":
    main()
