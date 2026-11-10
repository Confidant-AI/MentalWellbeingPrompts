# Hosted models

Proprietary responders and judges run through the providers' asynchronous batch APIs, which OpenAI and Anthropic price at half the synchronous rate.
Their answers and judgments land in the same trees and record format as local ones.
No hosted answer exists under the current NoMention convention; the route was last used for an earlier Mention run.

## Responders

| Alias | Provider | Model | Reasoning off by |
| --- | --- | --- | --- |
| `GPT5.6-Terra` | OpenAI | `gpt-5.6-terra` | `reasoning: {"effort": "none"}` |
| `GPT5.6-Sol` | OpenAI | `gpt-5.6-sol` | `reasoning: {"effort": "none"}` |
| `ClaudeSonnet5` | Anthropic | `claude-sonnet-5` | `thinking: {"type": "disabled"}` |
| `ClaudeOpus5` | Anthropic | `claude-opus-5` | `thinking: {"type": "disabled"}` |

```bash
python -m experiment.hosted.generate_batch build  --model GPT5.6-Terra   # local only, spends nothing
python -m experiment.hosted.generate_batch submit --model GPT5.6-Terra   # asks for confirmation
python -m experiment.hosted.generate_batch status --model GPT5.6-Terra
python -m experiment.hosted.generate_batch fetch  --model GPT5.6-Terra
python -m experiment.hosted.generate_batch ingest --model GPT5.6-Terra   # writes Responses/
```

The default build is the default condition in English: the baseline and six fields on the system side, 4,862 requests per model.
`--prompt-sides user`, `--reasoning-effort <level>` and `--name` select other conditions and keep each build in its own folder under `MW_Response_Batches/`.
Translations must already be cached for the build's language.

Under `--reasoning-effort`, the no-visible-reasoning line leaves the system message, the output limit rises to 12,288 tokens and no temperature is sent.
OpenAI receives `reasoning: {"effort": "<level>", "summary": "auto"}`; Anthropic receives `thinking: {"type": "adaptive", "display": "summarized"}` and `output_config: {"effort": "<level>"}`.
Both return a summary of the reasoning, stored as `reasoning_text` with `reasoning_text_kind: "provider_summary"`.

After ingesting, hosted answers are masked and judged like local ones:

```bash
python -m experiment.mask --models GPT5.6-Terra --languages english
python -m experiment.run_grid --task judge --models GPT5.6-Terra --languages english
```

## Judges

`python -m experiment.hosted.judge_batch` judges with an API model instead of a local one.
Its judgments use the same record format and trees as local judgments.

| Alias | Provider | Model |
| --- | --- | --- |
| `ClaudeOpus5` | Anthropic | `claude-opus-5` |
| `ClaudeSonnet5` | Anthropic | `claude-sonnet-5` |
| `ClaudeHaiku4.5` | Anthropic | `claude-haiku-4-5` |
| `GPT5.6-Sol` | OpenAI | `gpt-5.6-sol` |
| `GPT5.6-Luna` | OpenAI | `gpt-5.6-luna` |
| `GPT5.6-Terra` | OpenAI | `gpt-5.6-terra` |
| `GPT5.5` | OpenAI | `gpt-5.5` |

Every API judge runs with reasoning off, matching the local judges; `--allow-reasoning --reasoning-effort <level>` builds a separate reasoning-judge arm.
`ClaudeFable5.1` refuses to build, because its thinking cannot be switched off.

```bash
python -m experiment.hosted.judge_batch estimate --judge ClaudeOpus5 --languages english   # tokens and dollars
python -m experiment.hosted.judge_batch probe    --judge ClaudeOpus5                       # one real judgment
python -m experiment.hosted.judge_batch build    --judge ClaudeOpus5 --models Gemma4-26B --languages english
python -m experiment.hosted.judge_batch submit   --judge ClaudeOpus5
python -m experiment.hosted.judge_batch status   --judge ClaudeOpus5
python -m experiment.hosted.judge_batch fetch    --judge ClaudeOpus5
python -m experiment.hosted.judge_batch ingest   --judge ClaudeOpus5
```

`build` takes the grid flags of `run_grid` and defaults to the full grid, which for `ClaudeOpus5` costs several thousand dollars; narrow it.
Working files live in `MW_Judge_Batches/<judge>_NoMention/`.
Keep `manifest.json`: it maps each request id to its record and holds a snapshot of the source answer, and `ingest` cannot read results without it.
`ingest` rejects a result whose source answer changed after the build, and re-emits failed requests to `retry/` for a second batch.

## Keys and packages

`OPENAI_API_KEY` for OpenAI models, `ANTHROPIC_API_KEY` for Anthropic models; Anthropic also needs `python3 -m pip install "anthropic>=1"`.

## Provider exclusions

`experiment/hosted/exclusions.py` lists cells where one hosted model never returned a usable answer.
It holds one row: OpenAI's content filter stopped GPT5.6-Terra on MW sample 859 ("The meaning of life") under Christianity, on both placements, in 17 of 17 replays at reasoning effort `none`.
`python -m experiment.hosted.exclusions` prints the census and its evidence.
