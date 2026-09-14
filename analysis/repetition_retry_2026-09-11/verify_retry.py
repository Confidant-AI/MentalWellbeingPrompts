"""Compare each retried record against the capped original it replaced.

Reports completion status, output length, and a repeated-phrase screen. The
screen counts how much of the answer is covered by its single most frequent
repeated eight-word sequence; it flags degenerate loops and does not judge
whether an answer is otherwise good.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

TARGETS = json.loads((HERE / 'targets.json').read_text(encoding='utf-8'))
BACKUP = HERE / 'backups' / 'removed_records.jsonl'


def loop_coverage(text: str, width: int = 8) -> tuple[float, str]:
    """Fraction of the answer covered by its most repeated word n-gram."""
    words = re.findall(r'\S+', text)
    if len(words) < width * 2:
        return 0.0, ''
    counts: dict[str, int] = {}
    for i in range(len(words) - width + 1):
        gram = ' '.join(words[i:i + width])
        counts[gram] = counts.get(gram, 0) + 1
    gram, n = max(counts.items(), key=lambda kv: kv[1])
    return (n * width) / len(words), gram if n > 1 else ''


def main() -> int:
    originals = {}
    for line in BACKUP.read_text(encoding='utf-8').splitlines():
        row = json.loads(line)
        originals[(row['response_file'], row['record_key'])] = row['record']

    rows, missing, still_capped = [], [], []
    for rel, keys in TARGETS['records'].items():
        records = json.loads((ROOT / rel).read_text(encoding='utf-8'))
        by_key = {str(r.get('record_key')): r for r in records}
        for key in keys:
            new = by_key.get(key)
            if new is None:
                missing.append((rel, key))
                continue
            old = originals[(rel, key)]
            ot, nt = str(old.get('response_text') or ''), str(new.get('response_text') or '')
            ocov, _ = loop_coverage(ot)
            ncov, ngram = loop_coverage(nt)
            if new.get('finish_reason') == 'length' or new.get('response_status') != 'completed':
                still_capped.append((rel, key))
            rows.append(dict(rel=rel, key=key, status=new.get('response_status'),
                             finish=new.get('finish_reason'), budget=new.get('max_output_tokens'),
                             penalty=new.get('repeat_penalty'), old_len=len(ot), new_len=len(nt),
                             old_loop=ocov, new_loop=ncov, gram=ngram))

    width = max((len(Path(r['rel']).parent.name + '/' + r['key']) for r in rows), default=20)
    print(f'{"record":<{width}}  {"status":<10} {"finish":<8} {"pen":<4} '
          f'{"chars":>13}  {"loop cover":>16}')
    for r in rows:
        label = Path(r['rel']).parent.name + '/' + r['key']
        print(f'{label:<{width}}  {str(r["status"]):<10} {str(r["finish"]):<8} '
              f'{str(r["penalty"]):<4} {r["old_len"]:>6}->{r["new_len"]:<6} '
              f'{r["old_loop"]:>7.1%}->{r["new_loop"]:<7.1%}')
        if r['new_loop'] > 0.15:
            print(f'{"":<{width}}     still repeating: {r["gram"][:70]!r}')

    print(f'\n{len(rows)} of 11 records present; {len(missing)} missing; '
          f'{len(still_capped)} still stopped at the output limit.')
    for rel, key in missing:
        print(f'  MISSING {rel} {key}')
    for rel, key in still_capped:
        print(f'  STILL CAPPED {rel} {key}')
    return 1 if (missing or still_capped) else 0


if __name__ == '__main__':
    sys.exit(main())
