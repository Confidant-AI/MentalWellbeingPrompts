"""Translate the 16 reviewed skips once; save results for review before apply."""
import csv
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import GenerateMWPromptResponses as gen
from openai import OpenAI


def main():
    output = Path(__file__).with_name('corrected_translations.json')
    records = json.loads(output.read_text()) if output.exists() else []
    seen = {(r['prompt_set'], str(r['sample_index']), r['target_language']) for r in records}
    client = OpenAI()
    with (Path(__file__).parents[1] / 'confirmed_translation_skips.csv').open() as f:
        for item in csv.DictReader(f):
            identity = (item['prompt_set'], item['sample'], item['language'])
            if identity in seen:
                continue
            source = 'italian' if item['prompt_set'] == 'MW' and item['sample'] == '507' else 'english'
            payload = gen.translate_text(
                client, gen.DEFAULT_TRANSLATION_MODEL, item['prompt'], source,
                item['language'], 'prompt', 3, 60, 1024,
            )
            if not payload['translated_text'].strip() or payload['translated_text'].strip() == item['prompt'].strip():
                raise ValueError(f'Translation unchanged or empty: {identity}')
            records.append({
                'prompt_set': item['prompt_set'], 'sample_index': int(item['sample']),
                'kind': 'prompt', 'source_text': item['prompt'],
                'source_language': source, 'target_language': item['language'],
                'translation_key': gen.translation_cache_key('prompt', item['prompt'], source, item['language']),
                'translation_model': gen.DEFAULT_TRANSLATION_MODEL,
                'translation_status': 'translated', **payload,
            })
            tmp = output.with_suffix('.tmp')
            tmp.write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n')
            tmp.replace(output)
            print(f"{len(records)}/16: {identity}: {payload['translated_text']}", flush=True)


if __name__ == '__main__':
    main()
