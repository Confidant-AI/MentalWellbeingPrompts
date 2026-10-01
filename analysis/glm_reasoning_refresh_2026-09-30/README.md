# GLM reasoning refresh on vibranium

The existing GLM reasoning corpus has 1,509 capped responses and 1,102
completed responses with thinking text in the answer. The new run stages a
replacement under this directory. It does not overwrite `MW_Responses`.

## Why the first audit failed

The `t02_r115` pilot deliberately selected known failures. It produced 42 of
49 records; four still reached the 12,288-token cap after three attempts and
seven Italian records were absent after a model-load error. A clean pilot was
incorrectly made a prerequisite for the full run, so the later `PHASE=full`
Slurm tasks exited before generation. That gate has been removed. Pilot audits
are diagnostic; the full run audits its own 29,172 expected records.

## Direct run

Run these commands **on vibranium** from the repository. The launcher uses
both visible GPUs by default, runs one language at a time, and prevents a
second copy of itself from running concurrently. It uses the GGUF publisher's
recommended sampling profile (temperature 1.0, top-p 0.95, min-p 0.01,
repetition penalty 1.0) and tries up to five times per failed key. The earlier
`t04_r120` pilot was stopped because its high repetition penalty produced
malformed, capped output. Its files remain in their separate staging root.

```bash
cd /data/yazanm/MentalWellbeingPrompts
mkdir -p analysis/glm_reasoning_refresh_2026-09-30
nohup bash analysis/glm_reasoning_refresh_2026-09-30/run_on_vibranium.sh pilot \
  > analysis/glm_reasoning_refresh_2026-09-30/vibranium_pilot_t10_r100_p095_m001.log 2>&1 &
echo $!
```

Check progress with `tail -f` on that log. The pilot has 49 selected records
in 14 cells, intentionally enriched for hard cases. Inspect the resulting
`pilot_t10_r100_p095_m001/audit/*_issues.csv`, `*_review.csv`, and sampled final answers.
The pilot does not need to reach 49/49 before the full run, because it is not
a representative sample. It should show a credible improvement over the first
pilot and no systematic thinking leak.

Then run the complete GLM reasoning arm with the same profile:

```bash
nohup bash analysis/glm_reasoning_refresh_2026-09-30/run_on_vibranium.sh full \
  > analysis/glm_reasoning_refresh_2026-09-30/vibranium_full_t10_r100_p095_m001.log 2>&1 &
echo $!
```

The full run attempts all 29,172 keys in all six languages and seven modes.
Every failed key is retained in the audit and rejected-attempt archive. The
launcher continues to other cells after a sample fails. Running the same full
command again resumes the staged output and retries only unresolved keys; it
does not regenerate accepted answers. If a key remains invalid under this
profile, the audit must continue to report it. Do not relabel it complete.

```bash
/data/yazanm/SychopancyAssumptions/.venv/bin/python \
  RunGLMReasoningRefresh.py summary --phase full \
  --output-root analysis/glm_reasoning_refresh_2026-09-30/full_t10_r100_p095_m001
```

The audit checks expected keys, completion status, obvious thinking leakage,
and provenance. It lists unusually short answers for manual review. It does
not judge mental-health quality or target-language fluency. Any remaining
invalid records require a documented new generation protocol or exclusion
from the analysis; a zero-issue result is never manufactured by the script.

The current responses and judgments remain untouched. After the full audit
and manual review, back up the originals before promoting staged files and
rerun dependent judgments. Report the GLM-specific sampling and retry rule
when comparing models.
