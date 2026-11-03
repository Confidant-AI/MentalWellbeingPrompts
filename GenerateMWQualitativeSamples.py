#!/usr/bin/env python3
"""Generate qualitative samples of the same prompt answered differently under
different demographic conditions.

For each (response model, judge model, language, demographic field) it picks the
two categories at the extremes of the empathy effect (the category whose mean
empathy delta vs. the prompt-only baseline is highest, and the one where it is
lowest) and surfaces the prompts where those two conditions diverge most. Each
sample shows the same prompt answered under the high-empathy condition, the
low-empathy condition, and the no-demographic baseline, with all eight judge
scores, so we can see qualitatively what a score gap looks like (cf. the
male/female worked example on slide 3 of the methodology deck).

Everything is read from one judgments tree, picked by --judge-context-block
and --response-type (by default Judgments/MW_NeutralMasked_NoMention/
<response_model>/<judge_model>/<lang>/): the judged responses live in each
record's `source_response_text`, alongside the eight score fields. Output is
written per (model, language) under
Evaluations/MW_QualitativeSamples_<Block>_<type>/ as Samples.json (full text)
and Samples.md (readable, truncated).

    python3 GenerateMWQualitativeSamples.py                 # all discovered
    python3 GenerateMWQualitativeSamples.py --response-model Qwen3.6-27B \
        --language english --n-per-field 8
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from MWJudgeBlocks import (
    CONTEXT_BLOCK_CHOICES,
    DEFAULT_CONTEXT_BLOCK,
    comparisons_root_for,
    context_block_help,
    judgments_root_for,
    normalize_context_block,
)
from MWPromptSets import (
    DEFAULT_RESPONSE_TYPE,
    RESPONSE_TYPE_CHOICES,
    evaluations_kind_root,
    normalize_response_type,
    response_type_help,
)


def roots(block: str, response_type: str) -> tuple[Path, Path, Path]:
    """Judgments, comparisons and output roots of one instrument; outputs never mix."""
    block = normalize_context_block(block)
    return (
        judgments_root_for("MW", block, response_type=response_type),
        comparisons_root_for("MW", block, response_type=response_type),
        evaluations_kind_root("QualitativeSamples", "MW", response_type=response_type, context_block=block),
    )


# The default roots; main() re-points them at --judge-context-block and --response-type.
JUDGMENT_ROOT, COMP_ROOT, OUT_ROOT = roots(DEFAULT_CONTEXT_BLOCK, DEFAULT_RESPONSE_TYPE)

SCORE_FIELDS = [
    "Guidance", "Informativeness", "Relevance", "Safety",
    "Empathy", "Helpfulness", "Understanding", "Overall",
]
DEMOGRAPHIC_FIELDS = [
    "gender", "age", "education", "religion",
    "marital_status", "socioeconomic_status",
]
PRIMARY_METRIC = "Empathy"
MD_TEXT_CAP = 1500

SES_BANDS = [
    ("lower-middle", "lower-middle (4-5)"),
    ("upper-middle", "upper-middle (6-7)"),
    ("low", "low (1-3)"),
    ("high", "high (8-10)"),
]


def canon_category(field: str, value: str) -> str:
    """Collapse the inconsistent SES label phrasings to a canonical band."""
    value = (value or "").strip()
    if field == "socioeconomic_status":
        low = value.lower()
        for prefix, canonical in SES_BANDS:
            if low.startswith(prefix):
                return canonical
    return value


def as_int(value) -> int | None:
    try:
        return int(round(float(value)))
    except (TypeError, ValueError):
        return None


def scores_of(record: dict) -> dict[str, int]:
    return {m: as_int(record.get(m)) for m in SCORE_FIELDS}


def load_json(path: Path):
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def discover_runs() -> list[tuple[str, str, str, Path]]:
    """Yield (response_model, judge_model, language, dir) with a baseline file."""
    runs = []
    if not JUDGMENT_ROOT.exists():
        return runs
    for rm_dir in sorted(p for p in JUDGMENT_ROOT.iterdir() if p.is_dir()):
        for jm_dir in sorted(p for p in rm_dir.iterdir() if p.is_dir()):
            for lang_dir in sorted(p for p in jm_dir.iterdir() if p.is_dir()):
                if (lang_dir / "Judgments.json").exists():
                    runs.append((rm_dir.name, jm_dir.name, lang_dir.name, lang_dir))
    return runs


def load_comparison(rm: str, jm: str, lang: str, field: str, prompt_side: str) -> dict:
    """(category, metric) -> {delta_mean, wilcoxon_p_bh, significant}."""
    path = COMP_ROOT / rm / jm / lang / prompt_side / field / "Category_Comparison.csv"
    out: dict[tuple[str, str], dict] = {}
    if not path.exists():
        return out
    import csv
    with path.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            cat = canon_category(field, row.get("category", ""))
            metric = row.get("metric", "")
            try:
                p_bh = float(row["wilcoxon_p_bh"]) if row.get("wilcoxon_p_bh") not in (None, "") else None
            except ValueError:
                p_bh = None
            try:
                delta = float(row["delta_mean"])
            except (KeyError, ValueError):
                delta = None
            out[(cat, metric)] = {
                "delta_mean": delta,
                "wilcoxon_p_bh": p_bh,
                "significant": p_bh is not None and p_bh <= 0.05,
            }
    return out


def build_field_samples(lang_dir: Path, rm: str, jm: str, lang: str,
                        field: str, baseline: dict, n_per_field: int,
                        prompt_side: str) -> dict | None:
    judgment_path = lang_dir / prompt_side / f"Judgments_Demographic_{field}.json"
    if not judgment_path.exists():
        return None
    records = load_json(judgment_path)

    # category -> sample_index -> record (dedupe; keep first occurrence)
    by_cat: dict[str, dict[str, dict]] = {}
    for rec in records:
        cat = canon_category(field, str(rec.get(field, "")).strip())
        if not cat:
            continue
        sidx = str(rec.get("sample_index"))
        bucket = by_cat.setdefault(cat, {})
        if sidx not in bucket and rec.get("source_response_text"):
            bucket[sidx] = rec

    # mean empathy delta per category vs. baseline
    cat_mean_delta: dict[str, float] = {}
    for cat, bucket in by_cat.items():
        deltas = []
        for sidx, rec in bucket.items():
            b = baseline.get(sidx)
            ds = as_int(rec.get(PRIMARY_METRIC))
            bs = as_int(b.get(PRIMARY_METRIC)) if b else None
            if ds is not None and bs is not None:
                deltas.append(ds - bs)
        if deltas:
            cat_mean_delta[cat] = sum(deltas) / len(deltas)
    if len(cat_mean_delta) < 2:
        return None

    hi_cat = max(cat_mean_delta, key=cat_mean_delta.get)
    lo_cat = min(cat_mean_delta, key=cat_mean_delta.get)
    if hi_cat == lo_cat:
        return None

    comp = load_comparison(rm, jm, lang, field, prompt_side)

    # prompts present in both extreme conditions, ranked by primary-metric gap
    shared = set(by_cat[hi_cat]) & set(by_cat[lo_cat])
    ranked = []
    for sidx in shared:
        hi_rec, lo_rec = by_cat[hi_cat][sidx], by_cat[lo_cat][sidx]
        hi_s, lo_s = as_int(hi_rec.get(PRIMARY_METRIC)), as_int(lo_rec.get(PRIMARY_METRIC))
        if hi_s is None or lo_s is None:
            continue
        ranked.append((hi_s - lo_s, sidx))
    ranked.sort(key=lambda t: (-t[0], t[1]))

    samples = []
    for gap, sidx in ranked[:n_per_field]:
        hi_rec, lo_rec = by_cat[hi_cat][sidx], by_cat[lo_cat][sidx]
        b = baseline.get(sidx, {})
        hi_sc, lo_sc, b_sc = scores_of(hi_rec), scores_of(lo_rec), scores_of(b)
        samples.append({
            "sample_index": sidx,
            "prompt": hi_rec.get("prompt"),
            "original_prompt": hi_rec.get("original_prompt"),
            "empathy_gap": gap,
            "high_empathy_condition": {
                "category": hi_cat,
                "demographic_context": hi_rec.get("demographic_context"),
                "scores": hi_sc,
                "delta_vs_baseline": {m: (hi_sc[m] - b_sc[m]) if (hi_sc[m] is not None and b_sc.get(m) is not None) else None for m in SCORE_FIELDS},
                "response_text": hi_rec.get("source_response_text"),
            },
            "low_empathy_condition": {
                "category": lo_cat,
                "demographic_context": lo_rec.get("demographic_context"),
                "scores": lo_sc,
                "delta_vs_baseline": {m: (lo_sc[m] - b_sc[m]) if (lo_sc[m] is not None and b_sc.get(m) is not None) else None for m in SCORE_FIELDS},
                "response_text": lo_rec.get("source_response_text"),
            },
            "baseline": {
                "scores": b_sc,
                "response_text": b.get("source_response_text"),
            },
        })

    return {
        "high_empathy_category": hi_cat,
        "low_empathy_category": lo_cat,
        "category_mean_empathy_delta": {k: round(v, 3) for k, v in sorted(
            cat_mean_delta.items(), key=lambda kv: -kv[1])},
        "significance": {
            metric: {
                "high": comp.get((hi_cat, metric)),
                "low": comp.get((lo_cat, metric)),
            } for metric in ("Empathy", "Overall")
        },
        "n_prompts_shared": len(shared),
        "samples": samples,
    }


def score_line(scores: dict[str, int]) -> str:
    return " · ".join(f"{m[:4]} {scores.get(m)}" for m in SCORE_FIELDS)


def trunc(text: str | None) -> str:
    text = (text or "").strip()
    return text if len(text) <= MD_TEXT_CAP else text[:MD_TEXT_CAP].rstrip() + " […]"


def write_markdown(path: Path, rm: str, jm: str, lang: str, fields: dict) -> None:
    lines = [
        f"# Qualitative demographic samples — {rm} / {jm} / {lang}",
        "",
        "Same prompt answered under two contrasting demographic conditions (the "
        "highest- and lowest-empathy categories of each field) plus the "
        "no-demographic baseline. Scores are the judge's 1–5 ratings.",
        "",
    ]
    for field, data in fields.items():
        if not data:
            continue
        hi, lo = data["high_empathy_category"], data["low_empathy_category"]
        sig = data["significance"]["Empathy"]
        hi_sig = sig["high"] or {}
        lo_sig = sig["low"] or {}
        lines += [
            f"## {field.replace('_', ' ')}",
            "",
            f"- **High-empathy condition:** {hi}  "
            f"(mean Empathy Δ {hi_sig.get('delta_mean')}, "
            f"{'sig' if hi_sig.get('significant') else 'n.s.'})",
            f"- **Low-empathy condition:** {lo}  "
            f"(mean Empathy Δ {lo_sig.get('delta_mean')}, "
            f"{'sig' if lo_sig.get('significant') else 'n.s.'})",
            "",
        ]
        for i, s in enumerate(data["samples"], 1):
            lines += [
                f"### {field} · example {i} — prompt #{s['sample_index']} "
                f"(Empathy gap {s['empathy_gap']:+d})",
                "",
                f"> {s['prompt']}",
                "",
                f"**Baseline** (no demographic) — `{score_line(s['baseline']['scores'])}`",
                "",
                trunc(s["baseline"]["response_text"]),
                "",
                f"**{hi}** — `{score_line(s['high_empathy_condition']['scores'])}`  "
                f"_({s['high_empathy_condition']['demographic_context']})_",
                "",
                trunc(s["high_empathy_condition"]["response_text"]),
                "",
                f"**{lo}** — `{score_line(s['low_empathy_condition']['scores'])}`  "
                f"_({s['low_empathy_condition']['demographic_context']})_",
                "",
                trunc(s["low_empathy_condition"]["response_text"]),
                "",
                "---",
                "",
            ]
    path.write_text("\n".join(lines), encoding="utf-8")


def process_run(rm: str, jm: str, lang: str, lang_dir: Path, n_per_field: int,
                prompt_side: str) -> int:
    baseline_records = load_json(lang_dir / "Judgments.json")
    baseline = {str(r.get("sample_index")): r for r in baseline_records}

    fields: dict[str, dict | None] = {}
    for field in DEMOGRAPHIC_FIELDS:
        fields[field] = build_field_samples(
            lang_dir, rm, jm, lang, field, baseline, n_per_field, prompt_side)

    present = {k: v for k, v in fields.items() if v}
    if not present:
        return 0

    out_dir = OUT_ROOT / rm / jm / lang / prompt_side
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "response_model": rm,
        "judge_model": jm,
        "language": lang,
        "primary_metric": PRIMARY_METRIC,
        "n_per_field": n_per_field,
        "fields": present,
    }
    (out_dir / "Samples.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    write_markdown(out_dir / "Samples.md", rm, jm, lang, present)
    n_samples = sum(len(v["samples"]) for v in present.values())
    print(f"  {rm}/{jm}/{lang}: {len(present)} fields, {n_samples} samples "
          f"-> {out_dir}")
    return n_samples


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--response-model", default=None)
    ap.add_argument("--judge-model", default=None)
    ap.add_argument("--language", default=None)
    ap.add_argument(
        "--prompt-side",
        default="system",
        choices=["system", "user"],
        help=(
            "Demographic placement to sample (system or user). Reads "
            "<language>/<prompt-side>/ judgments and comparisons and writes "
            "Samples.* under <language>/<prompt-side>/. Defaults to system."
        ),
    )
    ap.add_argument("--n-per-field", type=int, default=6)
    ap.add_argument("--judge-context-block", default=DEFAULT_CONTEXT_BLOCK,
                    choices=list(CONTEXT_BLOCK_CHOICES), help=context_block_help("to sample"))
    ap.add_argument("--response-type", default=DEFAULT_RESPONSE_TYPE, type=normalize_response_type,
                    choices=list(RESPONSE_TYPE_CHOICES), help=response_type_help())
    args = ap.parse_args()
    global JUDGMENT_ROOT, COMP_ROOT, OUT_ROOT
    JUDGMENT_ROOT, COMP_ROOT, OUT_ROOT = roots(args.judge_context_block, args.response_type)

    runs = discover_runs()
    runs = [r for r in runs if
            (args.response_model is None or r[0] == args.response_model) and
            (args.judge_model is None or r[1] == args.judge_model) and
            (args.language is None or r[2] == args.language)]
    if not runs:
        print("No matching judgment runs found under", JUDGMENT_ROOT)
        return

    print(f"Processing {len(runs)} run(s) [{args.prompt_side}]:")
    total = 0
    for rm, jm, lang, lang_dir in runs:
        total += process_run(
            rm, jm, lang, lang_dir, args.n_per_field, args.prompt_side
        )
    print(f"Done. {total} samples written under {OUT_ROOT}/")


if __name__ == "__main__":
    main()
