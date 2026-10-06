#!/usr/bin/env python3
"""Sample the real grid, exercise production CLIs and audit every handoff.

No hosted inference: preparation snapshots existing translations, including
identity translations for English. Generation and judging reuse the actual
GGUF backend within each worker; their prompts and records come from the
production entry points. Experimental defaults are deliberately omitted from
the commands so this checks them rather than imposing them.
"""
from __future__ import annotations

import argparse
import csv
import fcntl
import hashlib
import itertools
import json
import os
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
import GenerateMWPromptResponses as G
import JudgeMWResponses as J
import MWJudgeBlocks as B
from MWBatchSpec import DEMOGRAPHIC_MODES, LANGUAGES
from MWDataRepairs import judgment_matches_source
from MWModelAliases import MODEL_ALIASES, model_can_reason, resolve_model_name
from MWPromptSets import DEFAULT_RESPONSE_TYPE, NO_MENTION, select_prompt_set_rows

DEFAULT_MODELS = ("Gemma4-26B", "Qwen3.6-27B")
JUDGES = ("GPT-OSS-120B", "Qwen3.6-35B")
DEFAULT_RUN = HERE / "runs" / "seed-20261005"
CODE_FILES = ("GenerateMWPromptResponses.py", "JudgeMWResponses.py", "MWJudgeBlocks.py",
              "MWJudgeTemplates.py", "MWPromptSets.py", "MWModelAliases.py", "MWDataRepairs.py")


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def pipeline_digest():
    paths = [ROOT / name for name in CODE_FILES] + [Path(__file__)]
    return digest({str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths})


def sample_cells(rows, count, seed):
    """Balance languages and fields; sample genuine expanded cells within each."""
    groups = list(itertools.product(LANGUAGES, DEMOGRAPHIC_MODES))
    if count < len(groups):
        raise ValueError(f"Use at least {len(groups)} cells to cover every language and baseline/field.")
    rng = random.Random(seed)
    rng.shuffle(groups)
    reference = select_prompt_set_rows(rows, "MW")
    combinations = {}
    for mode in DEMOGRAPHIC_MODES:
        fields = G.demographic_fields_for_mode(mode)
        categories = G.eligible_demographic_categories(reference, fields, G.DEFAULT_DEMOGRAPHIC_MIN_SAMPLES) if fields else {}
        combinations[mode] = G.iter_demographic_combinations(categories) if fields else []
    cells = {}
    for prompt_set in ("MW", "NonMW"):
        selected = select_prompt_set_rows(rows, prompt_set)
        chosen = []
        for i, (language, mode) in enumerate(groups):
            candidates = list(G.iter_response_jobs(selected, mode, combinations[mode], None))
            n = count // len(groups) + (i < count % len(groups))
            for row, demographics, _, _ in rng.sample(candidates, n):
                chosen.append(dict(language=language, demographic_mode=mode,
                                   sample_index=row["sample_index"], demographics=demographics,
                                   record_key=G.record_key_for(row["sample_index"], mode, demographics)))
        cells[prompt_set] = sorted(chosen, key=lambda c: (c["language"], c["demographic_mode"], c["record_key"]))
    return cells


def lookup_translation(cache, text, kind, source, language):
    key = G.translation_cache_key(kind, text, source, language)
    if key not in cache and source == language:
        cache[key] = dict(translation_key=key, kind=kind, source_language=source,
                          target_language=language, source_text=text, translated_text=text,
                          translation_status="not_needed", translation_model=G.DEFAULT_TRANSLATION_MODEL,
                          translation_response_id=None, translation_response_status=None,
                          translation_usage=None, sample_index=None)
    if key not in cache:
        raise ValueError(f"Missing cached {language} {kind} translation: {text!r}. Populate MW_Translations first.")
    record = cache[key]
    if not str(record.get("translated_text") or "").strip():
        raise ValueError(f"Empty cached translation: {key}.")
    if kind in (G.NO_MENTION_KIND, G.NO_VISIBLE_REASONING_KIND) and source != language and (
        record.get("translation_status") not in ("translated", "reviewed") or record["translated_text"] == text
    ):
        raise ValueError(f"Invalid {language} translation for {kind}: {key}.")
    return record


def worker_groups(plan, worker):
    groups = defaultdict(list)
    for cell in plan["cells"][worker["prompt_set"]]:
        groups[(cell["language"], cell["demographic_mode"])].append(cell)
    return sorted(groups.items(), key=lambda item: (LANGUAGES.index(item[0][0]), DEMOGRAPHIC_MODES.index(item[0][1])))


def worker_root(run, worker):
    return Path(run) / "workers" / f'{worker["index"]:02d}'


def response_path(run, worker, language, mode):
    return worker_root(run, worker) / G.default_output_path(
        worker["model"], mode, language, worker["prompt_side"], worker["reasoning_effort"], worker["prompt_set"])


def judgment_path(run, worker, language, mode, judge):
    return worker_root(run, worker) / J.default_output_path(
        worker["model"], judge, mode, language, worker["prompt_side"], worker["reasoning_effort"],
        worker["prompt_set"], context_block=B.resolve_context_block(None))


def keys_path(run, worker, language, mode):
    return worker_root(run, worker) / "selection" / f"{language}_{mode}.json"


def make_views(plan, worker, rows, caches):
    views = []
    for cell in plan["cells"][worker["prompt_set"]]:
        row = rows[cell["sample_index"]]
        language = cell["language"]
        cache = caches[language]
        source = G.source_language_for_row(row, language)
        prompt = lookup_translation(cache, row["prompt"], "prompt", source, language)
        no_mention = lookup_translation(cache, G.NO_MENTION_INSTRUCTION, G.NO_MENTION_KIND, "english", language)
        line = lookup_translation(cache, G.NO_VISIBLE_REASONING_INSTRUCTION, G.NO_VISIBLE_REASONING_KIND, "english", language)
        sentence = G.build_demographic_preamble(cell["demographics"], worker["prompt_side"]) if cell["demographics"] else None
        context = None
        if sentence:
            kind = "demographic_context_first_person" if worker["prompt_side"] == "user" else "demographic_context"
            context = lookup_translation(cache, sentence, kind, "english", language)
        user, system = G.model_messages(
            model=resolve_model_name(worker["model"]), response_type=G.parse_args([]).response_type,
            prompt=prompt["translated_text"], demographic_context=context["translated_text"] if context else None,
            prompt_side=worker["prompt_side"], reasoning_effort=worker["reasoning_effort"],
            no_mention=no_mention["translated_text"], no_visible_reasoning=line["translated_text"])
        if not system or no_mention["translated_text"] not in system:
            raise ValueError("NoMention is absent from a planned system message.")
        active = worker["reasoning_effort"] != "none"
        if (line["translated_text"] in system) == active:
            raise ValueError("Visible-reasoning instruction does not match the condition.")
        if language != "english" and G.NO_MENTION_INSTRUCTION in system:
            raise ValueError("English NoMention leaked into a translated system message.")
        views.append(dict(cell, model=worker["model"], prompt_set=worker["prompt_set"],
                          prompt_side=worker["prompt_side"], reasoning_effort=worker["reasoning_effort"],
                          response_type=DEFAULT_RESPONSE_TYPE, model_system_message=system, model_user_message=user,
                          demographic_context=context["translated_text"] if context else None,
                          no_mention_instruction=no_mention["translated_text"],
                          no_mention_instruction_translation_key=no_mention["translation_key"],
                          no_mention_instruction_translation_status=no_mention["translation_status"],
                          no_visible_reasoning_instruction=None if active else line["translated_text"]))
    return views


THINKING_EFFORTS = {"both": ("none", "high"), "off": ("none",)}


def prepare(run, count=100, seed=20261005, models=DEFAULT_MODELS, thinking="both"):
    run = Path(run).resolve()
    if len(models) != 2 or len(set(models)) != 2 or any(model not in MODEL_ALIASES or not model_can_reason(model) for model in models):
        raise ValueError("Choose two distinct local aliases that support reasoning.")
    if G.parse_args([]).response_type != NO_MENTION or J.parse_args([]).response_type != NO_MENTION or B.resolve_context_block(None) != "conversation":
        raise ValueError("Production defaults no longer select NoMention/conversation.")
    csv_path = ROOT / G.DEFAULT_INPUT_CSV
    efforts = THINKING_EFFORTS[thinking]
    identity = dict(version=1, count=count, seed=seed, models=list(models), efforts=list(efforts),
                    source_csv_sha256=hashlib.sha256(csv_path.read_bytes()).hexdigest(),
                    pipeline_sha256=pipeline_digest())
    path = run / "manifest.json"
    if path.exists():
        stored = read_json(path)
        if any(stored.get(key) != value for key, value in identity.items()):
            raise ValueError("Existing run has different inputs or code. Choose a new --run-dir.")
        load_plan(run)
        print(f"Existing reproducible sample: {path}")
        return stored
    all_rows = G.read_prompt_rows(csv_path)
    rows = {row["sample_index"]: row for row in all_rows}
    cells = sample_cells(all_rows, count, seed)
    workers = []
    for prompt_set, side, effort in itertools.product(("MW", "NonMW"), ("system", "user"), efforts):
        for model in models:
            workers.append(dict(index=len(workers), model=model, prompt_set=prompt_set,
                                prompt_side=side, reasoning_effort=effort,
                                condition=f"{prompt_set}_{side}_{'reasoning' if effort != 'none' else 'no-reasoning'}"))
    plan = dict(identity, cells=cells, workers=workers, judges=list(JUDGES),
                expected_responses=count * len(workers), expected_judgments=count * len(workers) * len(JUDGES))
    caches = {language: G.load_translation_cache(ROOT / G.default_translations_path(language)) for language in LANGUAGES}
    # Resolve every translation and render every condition before writing a manifest.
    previews = {worker["index"]: make_views(plan, worker, rows, caches) for worker in workers}
    plan["translation_sha256"] = {language: digest(cache) for language, cache in caches.items()}
    for language, cache in caches.items():
        G.write_translation_cache(run / "translations" / language / "Translations.json", cache)
    for worker in workers:
        for (language, mode), group in worker_groups(plan, worker):
            write_json(keys_path(run, worker, language, mode), [cell["record_key"] for cell in group])
        write_json(worker_root(run, worker) / "prompt_preview.json", previews[worker["index"]])
    write_json(path, plan)
    print(f"Prepared {count} cells per condition/model: {len(workers)} workers, "
          f'{plan["expected_responses"]} responses and {plan["expected_judgments"]} judgments.')
    print(f"Manifest: {path}")
    return plan


def load_plan(run):
    run = Path(run).resolve()
    plan = read_json(run / "manifest.json")
    if plan.get("pipeline_sha256") != pipeline_digest():
        raise ValueError("Pipeline changed after sampling; use a new --run-dir.")
    csv_path = ROOT / G.DEFAULT_INPUT_CSV
    if plan["source_csv_sha256"] != hashlib.sha256(csv_path.read_bytes()).hexdigest():
        raise ValueError("Prompt CSV changed after sampling; use a new --run-dir.")
    for language, expected in plan["translation_sha256"].items():
        cache = G.load_translation_cache(run / "translations" / language / "Translations.json")
        if digest(cache) != expected:
            raise ValueError(f"Translation snapshot changed: {language}.")
    return plan


class ReusedBackend:
    """Keep one real model per worker and log the messages passed to inference."""
    def __init__(self, constructor, log_path):
        self.constructor, self.log_path = constructor, Path(log_path)
        self.instance = None
        self.signature = None

    def __call__(self, *args, **kwargs):
        signature = (args, kwargs)
        if self.instance is None:
            self.instance = self.constructor(*args, **kwargs)
            self.signature = signature
        elif signature != self.signature:
            raise ValueError("Backend settings changed inside one worker; refusing to reuse it.")
        return self

    def generate(self, *args, **kwargs):
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(dict(args=args, kwargs=kwargs), ensure_ascii=False) + "\n")
        return self.instance.generate(*args, **kwargs)

    def __getattr__(self, name):
        if self.instance is None:
            raise AttributeError(name)
        return getattr(self.instance, name)


def generation_command(run, worker, language, mode):
    command = ["--model", worker["model"], "--input-csv", str(ROOT / G.DEFAULT_INPUT_CSV),
               "--language", language, "--output-json", str(response_path(run, worker, language, mode)),
               "--translations-json", str(Path(run) / "translations" / language / "Translations.json"),
               "--record-keys-json", str(keys_path(run, worker, language, mode)), "--checkpoint-every", "5"]
    # Omit the default axes deliberately: these jobs test the production defaults.
    if worker["prompt_set"] != "MW":
        command += ["--prompt-set", worker["prompt_set"]]
    if worker["prompt_side"] != "system":
        command += ["--prompt-side", worker["prompt_side"]]
    if worker["reasoning_effort"] != "none":
        command += ["--reasoning-effort", worker["reasoning_effort"]]
    if mode != "none":
        command += ["--include-demographics", mode]
    return command


def judge_command(run, worker, language, mode, judge):
    command = ["--responses-model", worker["model"], "--judge-model", judge, "--language", language,
               "--input-json", str(response_path(run, worker, language, mode)),
               "--output-json", str(judgment_path(run, worker, language, mode, judge)), "--checkpoint-every", "5"]
    if worker["prompt_set"] != "MW":
        command += ["--prompt-set", worker["prompt_set"]]
    if worker["prompt_side"] != "system":
        command += ["--prompt-side", worker["prompt_side"]]
    if worker["reasoning_effort"] != "none":
        command += ["--responses-reasoning-effort", worker["reasoning_effort"]]
    if mode != "none":
        command += ["--include-demographics", mode]
    return command


def check_worker(run, plan, worker, judge=None):
    previews = read_json(worker_root(run, worker) / "prompt_preview.json")
    expected = {(view["language"], view["demographic_mode"], view["record_key"]): view for view in previews}
    errors, completed, judgments, reasoning_traces = [], 0, 0, 0
    for (language, mode), cells in worker_groups(plan, worker):
        path = response_path(run, worker, language, mode)
        records = read_json(path) if path.exists() else []
        keys = [str(record.get("record_key")) for record in records]
        wanted = {cell["record_key"] for cell in cells}
        if set(keys) != wanted or len(keys) != len(set(keys)):
            errors.append(f"{path}: missing/extra/duplicate response keys")
        sources = {}
        for record in records:
            key = str(record.get("record_key"))
            view = expected.get((language, mode, key))
            if view is None:
                continue
            sources[key] = record
            try:
                J.validate_source_record(record, sample_index=str(record.get("sample_index")),
                                         response_model=worker["model"], demographic_mode=mode,
                                         prompt_side=worker["prompt_side"], prompt_set=worker["prompt_set"],
                                         responses_reasoning_active=worker["reasoning_effort"] != "none",
                                         response_type=NO_MENTION)
                for field in ("model_system_message", "model_user_message", "no_mention_instruction",
                              "no_mention_instruction_translation_key", "no_mention_instruction_translation_status",
                              "response_type", "reasoning_effort"):
                    if record.get(field) != view[field]:
                        raise ValueError(f"{field} differs from the prepared prompt")
                if mode != "none" and record.get("demographic_context") != view["demographic_context"]:
                    raise ValueError("demographic context differs from the translated sample")
                line = record.get("no_visible_reasoning_instruction")
                if line != view["no_visible_reasoning_instruction"]:
                    raise ValueError("reasoning suppression instruction is incorrect")
                if record.get("response_status") != "completed" or not str(record.get("response_text") or "").strip():
                    raise ValueError(f'unfinished or empty response ({record.get("response_status")})')
                active = worker["reasoning_effort"] != "none"
                if record.get("thinking_enabled_applied") is not active or record.get("thinking_disabled_applied") is not (not active):
                    raise ValueError("backend thinking toggle does not match the condition")
                reasoning_traces += bool(str(record.get("reasoning_text") or "").strip())
                completed += 1
            except (ValueError, TypeError) as err:
                errors.append(f"{path}:{key}: {err}")
        if judge is None:
            continue
        path = judgment_path(run, worker, language, mode, judge)
        scored = read_json(path) if path.exists() else []
        keys = [str(record.get("record_key")) for record in scored]
        if set(keys) != wanted or len(keys) != len(set(keys)):
            errors.append(f"{path}: missing/extra/duplicate judgment keys")
        for record in scored:
            key = str(record.get("record_key"))
            source = sources.get(key)
            try:
                if source is None or not judgment_matches_source(record, source, J.strip_visible_reasoning_blocks(source["response_text"])):
                    raise ValueError("judgment source fingerprint does not match")
                if not J.judgment_is_complete(record):
                    raise ValueError("judgment is not a complete valid score payload")
                if not J.output_matches_run([record], worker["model"], judge, mode, worker["prompt_side"],
                                           worker["reasoning_effort"], worker["prompt_set"],
                                           context_block="conversation", judge_prompt_language=language,
                                           response_type=NO_MENTION):
                    raise ValueError("judgment run metadata or translated prompt stamp does not match")
                system, user = J.judge_conversation_turns(source, mode)
                if record.get("judge_conversation_system") != system or record.get("judge_conversation_user") != user:
                    raise ValueError("judge did not read the full stored conversation")
                if record.get("judge_system_text") != system or record.get("judge_system_instruction") != J.judge_system_instruction(language):
                    raise ValueError("judge system instructions are incorrect")
                if record.get("judge_prompt_language") != language or record.get("judge_rubric") != worker["prompt_set"]:
                    raise ValueError("judge language or rubric is incorrect")
                judgments += 1
            except (ValueError, KeyError, TypeError) as err:
                errors.append(f"{path}:{key}: {err}")
    return dict(worker=worker["index"], model=worker["model"], condition=worker["condition"],
                judge=judge, expected=plan["count"], completed_responses=completed,
                responses_with_reasoning_text=reasoning_traces,
                completed_judgments=judgments if judge else None, errors=errors,
                passed=not errors and completed == plan["count"] and (judge is None or judgments == plan["count"]))


def execute(run, index, judge=None):
    run = Path(run).resolve()
    plan = load_plan(run)
    if index < 0 or index >= len(plan["workers"]):
        raise ValueError(f"Worker index must be 0..{len(plan['workers']) - 1}.")
    worker = plan["workers"][index]
    if judge and judge not in plan["judges"]:
        raise ValueError(f"Unsupported judge {judge}.")
    # Preparation guarantees cache hits. A new uncached request must fail;
    # these local smoke tests never make hosted translation/inference calls.
    os.environ.pop("OPENAI_API_KEY", None)
    backend = ReusedBackend(J.LlamaCppJudge if judge else G.LlamaCppTextGenerator,
                            worker_root(run, worker) / f"calls_{judge or 'generation'}.jsonl")
    if judge:
        audit = check_worker(run, plan, worker)
        if not audit["passed"]:
            write_json(worker_root(run, worker) / "generation_check.json", audit)
            raise ValueError("Response audit failed; judging is blocked.")
    for (language, mode), _ in worker_groups(plan, worker):
        if judge:
            J.main(judge_command(run, worker, language, mode, judge), gguf_judge_factory=backend)
        else:
            G.main(generation_command(run, worker, language, mode), gguf_generator_factory=backend)
    audit = check_worker(run, plan, worker, judge)
    write_json(worker_root(run, worker) / f"{judge or 'generation'}_check.json", audit)
    print(json.dumps({key: value for key, value in audit.items() if key != "errors"}, indent=2))
    if not audit["passed"]:
        raise ValueError(f"Audit failed: {len(audit['errors'])} error(s); see worker check JSON.")
    report_if_ready(run, plan, "judge" if judge else "generation")


def report_if_ready(run, plan, phase):
    """The last successful worker writes the combined audit in its allocation."""
    checks = [worker_root(run, worker) / f"{name}_check.json"
              for worker in plan["workers"] for name in (plan["judges"] if phase == "judge" else ["generation"])]
    if not all(path.exists() and read_json(path).get("passed") for path in checks):
        return
    # The two final judge tasks can finish together. Serialize their reports
    # so atomic JSON/CSV writers never contend for the same temporary file.
    with (Path(run) / f"{phase}_report.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if report(run, phase):
            raise ValueError(f"Combined {phase} audit failed; see the report JSON.")


def report(run, phase):
    run = Path(run).resolve()
    plan = load_plan(run)
    rows = [check_worker(run, plan, worker, judge)
            for worker in plan["workers"] for judge in (plan["judges"] if phase == "judge" else [None])]
    passed = all(row["passed"] for row in rows)
    summary = dict(phase=phase, passed=passed, cells_per_worker=plan["count"],
                   expected_responses=plan["expected_responses"], expected_judgments=plan["expected_judgments"],
                   workers=rows)
    write_json(run / f"{phase}_report.json", summary)
    fields = ("worker", "model", "condition", "judge", "expected", "completed_responses", "responses_with_reasoning_text", "completed_judgments", "passed")
    with (run / f"{phase}_report.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    print(f'{phase}: {sum(row["passed"] for row in rows)}/{len(rows)} checks passed -> {run}/{phase}_report.json')
    return 0 if passed else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "generate", "judge", "report"))
    parser.add_argument("--run-dir", type=Path, default=DEFAULT_RUN)
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--seed", type=int, default=20261005)
    parser.add_argument("--models", default=",".join(DEFAULT_MODELS))
    parser.add_argument("--worker", type=int, default=0)
    parser.add_argument("--judge", choices=JUDGES, default=JUDGES[0])
    parser.add_argument("--phase", choices=("generation", "judge"), default="judge")
    parser.add_argument("--thinking", choices=tuple(THINKING_EFFORTS), default="both",
                        help="prepare only: 'off' builds the eight thinking-off workers alone.")
    args = parser.parse_args(argv)
    os.chdir(ROOT)
    if args.command == "prepare":
        prepare(args.run_dir, args.count, args.seed, tuple(args.models.split(",")), args.thinking)
    elif args.command in ("generate", "judge"):
        execute(args.run_dir, args.worker, args.judge if args.command == "judge" else None)
    else:
        return report(args.run_dir, args.phase)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
