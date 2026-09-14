"""Run one GPU shard against frozen prompts; preserve raw output and validation failures."""
import argparse
import hashlib
import importlib.util
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location('frozen_judge', HERE / 'judge_runtime_snapshot.py')
J = importlib.util.module_from_spec(spec)
spec.loader.exec_module(J)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--shard', type=int, required=True)
    ap.add_argument('--shards', type=int, default=2)
    args = ap.parse_args()
    manifest = json.loads((HERE / 'manifest.json').read_text())
    for name, digest in manifest['hashes'].items():
        assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == digest, name
    records = {r['id']: r for r in json.loads((HERE / 'records.json').read_text())}
    prompts = {v: (HERE / f'prompt_{v}.txt').read_text() for v in ('original', 'examples')}
    jobs = [j for j in json.loads((HERE / 'jobs.json').read_text()) if j['job_id'] % args.shards == args.shard]
    path = HERE / f'results_{args.shard}.jsonl'
    done = {json.loads(s)['job_id'] for s in path.read_text().splitlines()} if path.exists() else set()
    jobs = [j for j in jobs if j['job_id'] not in done]
    print(f'{len(jobs)} jobs; CUDA_VISIBLE_DEVICES={os.environ.get("CUDA_VISIBLE_DEVICES")}', flush=True)
    if not jobs:
        return
    started = time.time()
    judge = J.LlamaCppJudge(model=J.resolve_model_name('Qwen3.6-35B'), n_gpu_layers=-1,
                            n_ctx=8192, n_threads=8, hf_cache_dir='/data/yazanm/huggingface_cache')
    judge.llm.set_seed(20260911)
    print(f'Model loaded in {time.time()-started:.1f}s', flush=True)
    (HERE / f'runtime_{args.shard}.json').write_text(json.dumps(dict(
        model_path=str(judge.llm.model_path), metadata=judge.llm.metadata,
        python=sys.version, gpu=os.environ.get('CUDA_VISIBLE_DEVICES'),
        llama_cpp_version=__import__('llama_cpp').__version__), indent=2))
    with path.open('a') as f:
        for i, job in enumerate(jobs):
            r = records[job['record_id']]
            prompt = prompts[job['variant']].format(context=r['prompt'], response=r['response'])
            out = dict(job, record_kind=r['kind'], prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest())
            t = time.time()
            try:
                generated = judge.generate(prompt, temperature=0.0, max_output_tokens=1024)
                out.update(generated)
                out['parsed'] = J.validate_judgment(J.parse_json_text(generated['raw_output']))
            except Exception as exc:
                out['error'] = repr(exc)
            out['seconds'] = time.time()-t
            f.write(json.dumps(out, ensure_ascii=False) + '\n')
            f.flush()
            if (i+1) % 10 == 0 or i+1 == len(jobs):
                print(f'{i+1}/{len(jobs)} jobs; elapsed {(time.time()-started)/60:.1f} min; latest {out["seconds"]:.1f}s; error={out.get("error")}', flush=True)
    print('Complete', flush=True)


if __name__ == '__main__':
    main()
