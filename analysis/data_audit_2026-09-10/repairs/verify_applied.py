"""Verify the applied changes and preserved snapshot records, without inference."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import GenerateMWPromptResponses as gen
from MWModelAliases import DEFAULT_RESPONSE_MODELS, DEFAULT_JUDGE_MODELS
from MWPromptSets import parse_corpus_path


def key(r):
    return str(r.get('record_key') or r['sample_index'])


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    applied=json.loads((OUT/'applied.json').read_text())
    hashes={x['path']:x for x in applied['files']}
    snapshot=Path((OUT.parent/'snapshot_path.txt').read_text().strip())
    verified=Counter()
    for line in (OUT/'backups/changed_records.jsonl').open():
        change=json.loads(line);path=ROOT/change['path'];raw=path.read_bytes()
        assert sha(raw)==hashes[change['path']]['after_sha256'],f'File changed since apply: {path}'
        current=json.loads(raw);by_key={key(r):r for r in current}
        assert len(by_key)==len(current),f'Duplicate key: {path}'
        assert not set(change['removed']) & set(by_key),f'Removed record reappeared: {path}'
        for k,item in change['modified'].items():
            assert by_key[k]==item['after'],(path,k)
        verified['removed_records']+=len(change['removed'])
        verified['recovered_records']+=len(change['modified'])
        verified['changed_files']+=1
        original=snapshot/change['path']
        if original.exists():
            old_raw=original.read_bytes()
            if sha(old_raw)==change['before_sha256'] and old_raw:
                before=json.loads(old_raw)
                expected={key(r):r for r in before if key(r) not in change['removed'] and key(r) not in change['modified']}
                after={k:r for k,r in by_key.items() if k not in change['modified']}
                assert expected==after,f'Unrelated records changed: {path}'
                verified['unchanged_records_compared_to_snapshot']+=len(expected)
                verified['files_compared_to_snapshot']+=1
    translations=json.loads((OUT/'corrected_translations.json').read_text())
    for r in translations:
        source=gen.source_language_for_row({'prompt':r['source_text'],'country':'incorrect fallback'},r['target_language'])
        assert source==r['source_language']
        cache_path=ROOT/'MW_Translations'/r['target_language']/'Translations.json'
        cache=gen.load_translation_cache(cache_path)
        found=gen.translate_text_cached(None,cache,cache_path,text=r['source_text'],kind='prompt',source_language=source,target_language=r['target_language'],translation_model=r['translation_model'],max_retries=1,request_timeout=1,max_output_tokens=1024)
        assert found['translated_text']==r['translated_text'] and found['translation_status']=='translated'
        assert not any(t.get('source_text')==r['source_text'] and t.get('kind')=='prompt' and t.get('translation_status')=='not_needed' for t in cache.values())
        verified['corrected_cached_translations']+=1
    manifest=json.loads((ROOT/'Legacy/MW_Batch_Runs/data_repairs.json').read_text())
    for path,keys in manifest['response_targets'].items():
        assert not set(keys) & set(manifest['deferred_response_keys'].get(path,[]))
    for root in ['Legacy/Responses/MW_Mention','Legacy/Judgments/MW_NoConversation_Mention','Legacy/Responses/NonMW_Mention','Legacy/Judgments/NonMW_NoConversation_Mention']:
        assert not list((ROOT/root).glob('**/reasoning-low'))
    for section in ['response_targets','judgment_targets']:
        for path,keys in manifest[section].items():
            spec=parse_corpus_path(path)
            if spec.model in DEFAULT_RESPONSE_MODELS and (spec.tree.stage!='Judgments' or spec.judge in DEFAULT_JUDGE_MODELS):
                verified[section+'_current_models']+=len(keys)
                verified[section+'_current_files']+=1
    (OUT/'verification.json').write_text(json.dumps(dict(verified),indent=2)+'\n')
    print(json.dumps(dict(verified),indent=2))


if __name__=='__main__':
    main()
