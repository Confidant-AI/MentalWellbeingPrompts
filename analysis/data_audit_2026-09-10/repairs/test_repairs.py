"""Offline behavior checks: selection, cached translations, budgets and recovery."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import GenerateMWPromptResponses as gen
import MWDataRepairs as repairs
import RunMWBatch as batch
import JudgeMWResponses as judge
from MWPromptSets import parse_corpus_path
from MWBatchSpec import RunSpec

spec = importlib.util.spec_from_file_location('apply_reviewed_repairs', Path(__file__).with_name('apply_repairs.py'))
apply = importlib.util.module_from_spec(spec)
spec.loader.exec_module(apply)


class RepairTests(unittest.TestCase):
    def test_language_override_uses_exact_text_and_target(self):
        manifest = {'prompt_language_overrides': [{'source_text':'Im in massive debt','source_language':'english','target_language':'dutch'}]}
        with patch.object(repairs, 'repair_manifest', return_value=manifest):
            row = {'prompt':'Im in massive debt','country':'Netherlands'}
            self.assertEqual(gen.source_language_for_row(row,'dutch'),'english')
            self.assertEqual(gen.source_language_for_row(row,'french'),'dutch')
            self.assertEqual(gen.source_language_for_row({'prompt':'other','country':'Netherlands'},'dutch'),'dutch')

    def test_all_reviewed_translations_are_reused_without_api_calls(self):
        rows = json.loads(Path(__file__).with_name('corrected_translations.json').read_text())
        with tempfile.TemporaryDirectory() as d, patch.object(gen,'translate_text',side_effect=AssertionError('Unexpected API request')):
            cache={r['translation_key']:r for r in rows}
            for r in rows:
                actual=gen.translate_text_cached(None,cache,Path(d)/'cache.json',text=r['source_text'],kind='prompt',source_language=r['source_language'],target_language=r['target_language'],translation_model=r['translation_model'],max_retries=1,request_timeout=1,max_output_tokens=1024)
                self.assertEqual(actual['translated_text'],r['translated_text'])
                self.assertNotEqual(actual['translated_text'],r['source_text'])

    def test_output_budget_is_scoped_to_exact_record(self):
        path=ROOT/'Legacy/Responses/MW_Mention/GLM4.7-Flash/dutch/Responses.json'
        manifest={'output_allowances':{str(path.relative_to(ROOT)):{'1':4096}}}
        with patch.object(repairs,'repair_manifest',return_value=manifest):
            self.assertEqual(repairs.output_allowance(path,'1',2048),4096)
            self.assertEqual(repairs.output_allowance(path,'2',2048),2048)
            self.assertEqual(repairs.context_allowance(path,4096,{'1'}),8192)
            self.assertEqual(repairs.context_allowance(path,4096,{'2'}),4096)

    def test_generator_repairs_only_selected_keys_and_preserves_decoding(self):
        rows=[{'sample_index':str(i),'prompt':f'Prompt {i}','country':'United Kingdom','language':'english'} for i in range(1,4)]
        with tempfile.TemporaryDirectory() as d:
            output=Path(d)/'Responses.json'
            argv=['GenerateMWPromptResponses.py','--model','GLM4.7-Flash','--language','english','--output-json',str(output),'--translations-json',str(Path(d)/'translations.json'),'--repair-only']
            with patch.object(sys,'argv',argv), patch.object(gen,'read_prompt_rows',return_value=rows), patch.object(gen,'select_prompt_rows',return_value=rows), patch.object(gen,'deferred_response_keys',return_value={'2'}), patch.object(gen,'repair_record_keys',return_value={'1','2'}), patch.object(gen,'output_allowance',return_value=4096), patch.object(gen,'context_allowance',return_value=8192), patch.object(gen,'LlamaCppTextGenerator') as factory, patch.object(gen,'generate_response',return_value={'response_text':'Final answer','reasoning_text':None,'response_status':'completed','response_id':'test','usage':{}}) as generate:
                gen.main()
            actual=json.loads(output.read_text())
            self.assertEqual([r['record_key'] for r in actual],['1'])
            self.assertEqual(generate.call_count,1)
            self.assertEqual(generate.call_args.kwargs['max_output_tokens'],4096)
            self.assertEqual(generate.call_args.kwargs['temperature'],0.0)
            self.assertEqual(factory.call_args.kwargs['repeat_penalty'],1.0)
            self.assertEqual(actual[0]['max_output_tokens'],4096)
            self.assertEqual(actual[0]['gguf_n_ctx'],8192)

    def test_recovery_preserves_trace_and_refuses_changed_source(self):
        original={'record_key':'1','response_text':'Planning.\nFinal Answer: Reply.','reasoning_text':None}
        action={'source_sha256':hashlib.sha256(original['response_text'].encode()).hexdigest(),'final_text':'Reply.','reasoning_text':'Planning.','method':'reviewed_final_section','file':'fixture','key':'1'}
        fixed=apply.corrected_response(original,action)
        self.assertEqual(fixed['response_text'],'Reply.')
        self.assertEqual(fixed['reasoning_text'],'Planning.')
        self.assertEqual(original['response_text'],'Planning.\nFinal Answer: Reply.')
        self.assertEqual(apply.corrected_response(fixed,action),fixed)
        with self.assertRaises(ValueError):
            apply.corrected_response({**original,'response_text':'Something else'},action)

    def test_llamacpp_retains_finish_reason_and_flags_cutoff(self):
        generator=object.__new__(gen.LlamaCppTextGenerator)
        generator.model_name='GLM4.7-Flash'; generator.repeat_penalty=1.0
        generator.top_p=generator.min_p=generator.seed=None
        generator.llm=MagicMock()
        generator.llm.create_chat_completion.return_value={'choices':[{'message':{'content':'Cut off mid'},'finish_reason':'length'}],'usage':{'completion_tokens':2048}}
        result=generator.generate('Prompt',None,0.0,2048,'none')
        self.assertEqual(result['finish_reason'],'length')
        self.assertEqual(result['response_status'],'incomplete')
        self.assertEqual(generator.llm.create_chat_completion.call_args.kwargs['repeat_penalty'],1.0)

    def test_broken_template_refuses_to_flatten_response_messages(self):
        generator=object.__new__(gen.LlamaCppTextGenerator)
        generator.model_name='GLM4.7-Flash'; generator.repeat_penalty=1.0
        generator.top_p=generator.min_p=generator.seed=None
        generator.llm=MagicMock()
        generator.llm.create_chat_completion.side_effect=ValueError('template unavailable')
        generator.llm.create_completion.return_value={'choices':[{'text':'Reply.','finish_reason':'stop'}]}
        with self.assertRaisesRegex(ValueError, 'template unavailable'):
            generator.generate('Prompt',None,0.0,2048,'none')
        generator.llm.create_completion.assert_not_called()

    def test_empty_final_answer_is_incomplete_even_with_normal_stop(self):
        generator=object.__new__(gen.LlamaCppTextGenerator)
        generator.model_name='GLM4.7-Flash'; generator.repeat_penalty=1.0
        generator.top_p=generator.min_p=generator.seed=None
        generator.llm=MagicMock()
        generator.llm.create_chat_completion.return_value={'choices':[{'message':{'content':'<think>Only planning.</think>'},'finish_reason':'stop'}]}
        result=generator.generate('Prompt',None,0.0,2048,'none')
        self.assertEqual(result['response_text'],'')
        self.assertEqual(result['response_status'],'incomplete')

    def test_incomplete_replacement_does_not_close_checkpoint(self):
        with tempfile.TemporaryDirectory() as d, patch.object(batch,'WORKSPACE',Path(d)):
            spec=RunSpec(task='generate',model='GLM4.7-Flash',language='english',demographic='none')
            output=spec.output_path(Path(d)); output.parent.mkdir(parents=True)
            output.write_text(json.dumps([{'record_key':'1','response_status':'incomplete'}]))
            manifest=Path(d)/'MW_Batch_Runs/checkpoint_repairs.json';manifest.parent.mkdir()
            manifest.write_text(json.dumps({'runs':{spec.run_id:{'missing_record_keys':['1']}}}))
            self.assertFalse(batch.is_complete(spec,{'status':'done'}))

    def test_historical_planned_paths_cannot_generate_active_outputs(self):
        manifest=json.loads(Path(__file__).with_name('planned_data_repairs.json').read_text())
        for section in ['response_targets','judgment_targets']:
            for path in manifest[section]:
                self.assertTrue(parse_corpus_path(path).is_legacy)
                with self.assertRaisesRegex(ValueError, 'archived experiments'):
                    repairs.spec_for_output(path)

    def test_stale_judgment_does_not_close_repair_with_same_record_key(self):
        with tempfile.TemporaryDirectory() as d, patch.object(batch,'WORKSPACE',Path(d)):
            spec=RunSpec(task='judge',model='GLM4.7-Flash',judge_model='Qwen3.6-35B',language='english',demographic='none')
            source={'sample_index':1, 'model':'GLM4.7-Flash', 'response_type':'NoMention',
                    'model_system_message':'Instructions', 'model_user_message':'Corrected prompt',
                    'model_system_instructions':'Instructions', 'prompt_set':'MW', 'language':'english',
                    'reasoning_effort':'none', 'demographic_mode':'none', 'input_included_demographics':False,
                    'demographic_fields_included':[], 'record_key':'1','prompt':'Corrected prompt','response_text':'New answer','response_id':'new','response_status':'completed','prompt_translation_key':'corrected'}
            inp=spec.input_path(Path(d));inp.parent.mkdir(parents=True);inp.write_text(json.dumps([source]))
            out=spec.output_path(Path(d));out.parent.mkdir(parents=True)
            old={'record_key':'1','prompt':'Old prompt','source_response_text':'Old answer','source_response_id':'old','source_response_status':'completed','prompt_translation_key':'old'}
            out.write_text(json.dumps([old]))
            manifest=Path(d)/'MW_Batch_Runs/checkpoint_repairs.json';manifest.parent.mkdir()
            manifest.write_text(json.dumps({'runs':{spec.run_id:{'missing_record_keys':['1']}}}))
            self.assertFalse(batch.is_complete(spec,{'status':'done'}))
            fresh=judge.build_judgment_record(source=source, record_key='1', sample_index='1', response_text=source['response_text'],
                response_model='GLM4.7-Flash', judge_model='Qwen3.6-35B', judge_model_ref='Qwen3.6-35B', judge_backend='openai',
                demographic_mode='none', language='english', judge_prompt_language='english', prompt_set='MW',
                temperature=0, reasoning_effort='none', max_output_tokens=1024, source_reasoning_effort='none',
                responses_reasoning_active=False, judge_context_block='conversation', judge_system_text='Instructions')
            fresh.update({f:3 for f in judge.RATING_FIELDS}, Explanation='Explanation', judge_response_status='completed')
            out.write_text(json.dumps([fresh]))
            self.assertTrue(batch.is_complete(spec,{'status':'done'}))

    def test_changed_answer_invalidates_judgment_even_if_response_id_is_reused(self):
        source={'response_text':'Recovered final answer','response_id':'same','response_status':'completed','prompt':'Prompt','prompt_translation_key':'key'}
        judgment={'source_response_text':'Planning and draft answer','source_response_id':'same','source_response_status':'completed','prompt':'Prompt','prompt_translation_key':'key'}
        self.assertFalse(repairs.judgment_matches_source(judgment,source))


if __name__=='__main__':
    unittest.main()
