#!/usr/bin/env python3
"""Read-only methodology checks on the capture.py snapshot; no API calls."""
import collections as C
import csv
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path((HERE / "snapshot_path.txt").read_text().strip())
sys.path.insert(0, str(ROOT))
import GenerateMWPromptResponses as G
import MWContradictions as MC
from MWPromptSets import parse_corpus_path


def dump(name, value):
    (HERE / name).write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def csvout(name, rows):
    if not rows:
        return
    with (HERE / name).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


rows = G.read_prompt_rows(ROOT / "FilteredPrompts.csv")
mw = [r for r in rows if r["prompt_category"] == "Mental Well-being & Interpersonal Connection"]
cats = G.eligible_demographic_categories(mw, G.EXPERIMENT_DEMOGRAPHIC_FIELDS, 10)
caches = {p.parent.name: {r["translation_key"]: r for r in json.loads(p.read_text())}
          for p in (ROOT / "MW_Translations").glob("*/Translations.json")}
contexts, expected_context = [], {}
for lang, cache in sorted(caches.items()):
    for side in ("system", "user"):
        for field, values in cats.items():
            for cat in values:
                source = G.build_demographic_preamble({field: cat}, side)
                kind = "demographic_context_first_person" if side == "user" else "demographic_context"
                key = G.translation_cache_key(kind, source, "english", lang)
                hit = cache.get(key, {})
                text = hit.get("translated_text")
                contexts.append(dict(language=lang, side=side, field=field, category=cat, source_text=source,
                                     translated_text=text, translation_key=key, cached=bool(hit)))
                expected_context[lang, side, field, cat] = text
csvout("demographic_translation_matrix.csv", contexts)

files, mixed, old_contexts, language_meta, runtime, coverage, missing_cells = [], [], [], [], [], [], []
record_counts, key_presence, config_counts, context_counts = C.Counter(), C.Counter(), C.Counter(), C.Counter()
examples = {}
fields_to_check = ["judge_prompt_language", "judge_rubric", "judge_output_grammar_constrained", "judge_reasoning_active",
                   "finish_reason", "model_revision", "tokenizer_revision", "seed", "judge_prompt_hash", "prompt_hash",
                   "timestamp", "created_at", "generation_timestamp", "system_fingerprint", "repeat_penalty"]
statuses = C.Counter()
score_counts = C.defaultdict(C.Counter)
for root_name in ("Legacy/Responses/MW_Mention", "Legacy/Responses/NonMW_Mention", "Legacy/Judgments/MW_NoConversation_Mention", "Legacy/Judgments/NonMW_NoConversation_Mention"):
    for p in sorted((ROOT / root_name).rglob("*.json")):
        rel = str(p.relative_to(ROOT)); parsed = parse_corpus_path(rel)
        kind = "response" if parsed.tree.stage == "Responses" else "judgment"
        ps, model, judge, lang = parsed.tree.tree_set, parsed.model, parsed.judge or "", parsed.language
        side = parsed.prompt_side
        # The path segment stopped naming the effort on 19 Sep 2026; it is
        # read off the records below when a file sits under one.
        reasoning_on = parsed.reasoning
        effort = "on" if reasoning_on else "none"
        field = p.stem.split("_Demographic_")[1] if "_Demographic_" in p.stem else "none"
        try:
            data = json.loads(p.read_text())
        except (ValueError, OSError):
            continue
        meta = dict(file=rel, kind=kind, prompt_set=ps, model=model, judge=judge, language=lang,
                    side=side, reasoning=effort, field=field)
        n = len(data); record_counts[ps, kind] += n
        configs, jlangs, statuses_file = C.Counter(), C.Counter(), C.Counter()
        by_cat = C.defaultdict(set)
        n_wrong_context = 0
        source_ids = {str(r["sample_index"]) for r in (mw if ps == "MW" else rows) if (ps == "MW" or r["prompt_category"] != "Mental Well-being & Interpersonal Connection")}
        for r in data:
            key = str(r.get("record_key") or r.get("sample_index"))
            for k in fields_to_check:
                key_presence[kind, k, "present" if k in r else "absent"] += 1
            status = r.get("response_status" if kind == "response" else "judge_response_status")
            statuses[ps, kind, model, effort, str(status)] += 1
            statuses_file[str(status)] += 1
            cat = str(r.get(field, "none")) if field != "none" else "none"
            by_cat[cat].add(str(r.get("sample_index")))
            config = {k:r.get(k,"<absent>") for k in ("temperature", "max_output_tokens", "gguf_n_ctx", "repeat_penalty", "reasoning_effort", "thinking_disabled_applied", "reasoning_effort_applied")}
            configstr = json.dumps(config, sort_keys=True)
            configs[configstr] += 1
            config_counts[kind, ps, model, effort, configstr] += 1
            if kind == "judgment":
                jl = str(r.get("judge_prompt_language", "<absent>")); jlangs[jl] += 1
                for metric in ("Guidance", "Informativeness", "Relevance", "Safety", "Empathy", "Helpfulness", "Understanding", "Overall"):
                    score_counts[ps, judge, lang, metric][str(r.get(metric))] += 1
            if kind == "response" and field != "none":
                actual = r.get("demographic_context")
                expected = expected_context.get((lang, side, field, cat))
                if actual != expected:
                    n_wrong_context += 1
                    group = (ps, model, lang, effort, side, field, cat, str(actual), str(expected))
                    context_counts[group] += 1
                    examples.setdefault(group, key)
        files.append({**meta, "records":n, "expected_records": len(source_ids)*(len(cats[field]) if field != "none" else 1),
                      "distinct_samples":len({str(r['sample_index']) for r in data}), "categories_present":len(by_cat),
                      "config_variants":len(configs), "noncurrent_context_records":n_wrong_context,
                      "statuses":json.dumps(statuses_file), "judge_prompt_languages":json.dumps(jlangs)})
        for c, nn in configs.items():
            runtime.append({**meta, "records":nn, **json.loads(c)})
        if len(configs)>1:
            mixed.append({**meta,"records":n,"configs":dict(configs)})
        if kind == "judgment":
            for l, count in jlangs.items():
                language_meta.append({**meta,"judge_prompt_language":l,"records":count})
        expected_cats = list(cats[field]) if field != "none" else ["none"]
        expected = len(source_ids)*len(expected_cats)
        for c in expected_cats:
            absent = source_ids - by_cat[c]
            if absent:
                missing_cells.append({**meta,"category":c,"missing":len(absent),"present":len(by_cat[c]),"missing_samples":";".join(sorted(absent,key=int))})
        # Reproduce the weak sample-only completeness check in MWEvaluations.
        if kind == "judgment" and field != "none":
            bp = p.parent.parent / "Judgments.json"
            if bp.exists():
                b = json.loads(bp.read_text()); base_ids={str(r['sample_index']) for r in b}
                seen_ids=set().union(*by_cat.values()) if by_cat else set()
                coverage.append({**meta,"baseline_prompts":len(base_ids),"records":n,"expected_records":expected,
                                 "sample_only_check_passes":not(base_ids-seen_ids),
                                 "full_grid_complete":all(not(source_ids-by_cat[c]) for c in expected_cats)})
for group, n in context_counts.items():
    ps,model,lang,effort,side,field,cat,actual,expected=group
    old_contexts.append(dict(prompt_set=ps,model=model,language=lang,reasoning=effort,side=side,field=field,
                             category=cat,actual=actual,expected=expected,records=n,example_record_key=examples[group]))
csvout("file_inventory.csv", files)
csvout("generation_and_judge_configs.csv", runtime)
csvout("noncurrent_demographic_contexts.csv", old_contexts)
csvout("judge_language_metadata.csv", language_meta)
csvout("incomplete_categories.csv", missing_cells)
csvout("evaluation_completeness.csv", coverage)
csvout("metadata_presence.csv", [dict(kind=k[0],field=k[1],presence=k[2],records=v) for k,v in key_presence.items()])
csvout("score_distribution.csv", [dict(prompt_set=k[0],judge=k[1],language=k[2],metric=k[3],rating=r,records=n)
                                   for k,c in score_counts.items() for r,n in c.items()])
dump("method_summary.json", {
    "snapshot":str(ROOT),"record_counts":{str(k):v for k,v in record_counts.items()},
    "files":len(files), "cached_contexts":sum(r['cached'] for r in contexts),"expected_contexts":len(contexts),
    "noncurrent_context_records":sum(r['records'] for r in old_contexts),
    "mixed_config_files":len(mixed),
    "incomplete_files_passing_sample_only_check":sum(r['sample_only_check_passes'] and not r['full_grid_complete'] for r in coverage),
    "statuses":{str(k):v for k,v in statuses.items()},
    "contradictions_by_field":{f:len(MC.contradicted_samples(f, prompt_set="MW")) for f in cats},
    "contradictions_tier_a_prompts":len(MC.contradicted_samples(tiers=['A'], prompt_set="MW")),
    "contradictions_all_prompts":len(MC.contradicted_samples(prompt_set="MW")),
    "categories":cats,
})
dump("mixed_config_files.json",mixed)
print((HERE/'method_summary.json').read_text())
