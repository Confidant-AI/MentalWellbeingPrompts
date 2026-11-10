# Environment and hardware

The results in this repository were produced on the Snellius cluster (SURF) with Slurm, between September and November 2026.
The job scripts themselves are site-specific and not part of the repository; this page records what they set up.

## Python

Stages 1-3 ran under Python 3.12.3 with CUDA 12.6.
`llama-cpp-python` must be built from source with CUDA; the build below targets both A100 (`sm_80`) and H100 (`sm_90`) cards:

```bash
python -m venv venv && source venv/bin/activate
CMAKE_ARGS="-DGGML_CUDA=on -DCMAKE_CUDA_ARCHITECTURES=80-real;90-real -DLLAMA_CURL=OFF" \
    pip install --no-cache-dir --no-binary :all: llama-cpp-python
pip install -r requirements.txt
python -c "import llama_cpp; assert llama_cpp.llama_supports_gpu_offload()"
```

`openai` is needed only to translate prompts into an uncached language or to call OpenAI models; it is imported when a client is created.
Stage 4 (`analysis/`) needs only `numpy`, `pandas` and `scipy`.

Weights download from Hugging Face on first use.
`HF_HOME` sets the cache; `hf_xet` and `hf_transfer` speed up the large judge files.
`HF_HUB_OFFLINE=1` pins a job to the cached files.

## GPUs

| Stage | Model | Weights | GPU used |
| --- | --- | --- | --- |
| 1 | the five responders | 8-17 GiB each | A100 40 GB |
| 2 | Gemma4-31B cleaner | Q4_K_M | A100 40 GB |
| 3 | Qwen3.6-35B judge | 20.6 GiB | A100 40 GB |
| 3 | GPT-OSS-120B judge | 59 GiB; 62,295 MiB on the card at context 8,192 | H100 94 GB |

GPT-OSS-120B does not fit a 40 GB card.
When the model does not fit, the judge steps the number of offloaded layers down (all, 24, 16, 8, 0) and runs slowly on the CPU instead of failing; check the offload it reports at start.

Under Slurm, a job step started with `srun` receives no GPU unless it asks for one (`srun --gres=gpu:1`).
Without that flag llama.cpp falls back to the CPU, keeps producing correct output at about a fifth of the speed, and reports no error.

## Speed

Measured on Snellius:

| Work | Card | Time |
| --- | --- | --- |
| GPT-OSS-120B judgment | H100 | 1.9 s alone; 2.9-3.5 s in production |
| Qwen3.6-35B judgment | A100 | 5.0 s alone; 5.6-7.2 s in production |

About 77% of a Qwen3.6-35B judgment is spent in llama.cpp's JSON-grammar sampling on the CPU.
Dropping the grammar would cut the time to about 1.3 s, but it changes the instrument and would make new judgments incomparable with the stored ones.

`python -m experiment.judge` writes its output file after every judgment by default.
Pass `--extra-judge-args "--checkpoint-every 25"` to `run_grid` for long runs; an interrupted run then re-judges at most 24 records.

## Running the grid as array jobs

The production jobs ran one Slurm array task per language, each calling `run_grid` for one condition:

```bash
python -m experiment.run_grid --task judge --judge-model GPT-OSS-120B \
    --languages "$LANGUAGE" --prompt-sides system \
    --extra-judge-args "--checkpoint-every 25"
```

A timed-out task resumes when the same command runs again.
Two jobs may run at once as long as they write different output files.
