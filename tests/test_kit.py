import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import kit
import evaluate
import releases

class BootstrapTest(unittest.TestCase):
    def test_check(self):
        with contextlib.redirect_stdout(io.StringIO()): self.assertEqual(kit.check(),0)
    def test_preview_apply_and_preserve(self):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
            p=Path(d).resolve(); (p/'AGENTS.md').write_text('owned')
            kit.init_project(p); self.assertFalse((p/'wiki').exists())
            kit.init_project(p,True); self.assertEqual((p/'AGENTS.md').read_text(),'owned')
            self.assertTrue((p/'wiki/index.md').exists())
            (p/'wiki/index.md').write_text('changed')
            kit.init_project(p,True); self.assertEqual((p/'wiki/index.md').read_text(),'changed')
            self.assertEqual(json.loads((p/'.agent-env/local.json').read_text())['global_wiki'],str(ROOT/'wiki'))
    def test_symlink(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as e:
            p=Path(d).resolve(); (p/'wiki').symlink_to(Path(e),target_is_directory=True)
            with self.assertRaises(ValueError): kit.init_project(p,True)
            self.assertFalse((p/'AGENTS.md').exists()); self.assertEqual(list(Path(e).iterdir()),[])
    def test_doctor_never_prints_secret(self):
        out=io.StringIO()
        with contextlib.redirect_stdout(out), patch.dict('os.environ',{'OPENAI_API_KEY':'secret-test-123'}): kit.doctor()
        self.assertIn('OPENAI_API_KEY',out.getvalue()); self.assertNotIn('secret-test-123',out.getvalue())

    def test_doctor_observes_versions_from_launcher_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            launchers = {
                'claude': root/'node_modules/@anthropic-ai/claude-code/cli.js',
                'codex': root/'.codex/packages/standalone/releases/0.162.1-aarch64-apple-darwin/bin/codex',
                'agy': root/'mise/installs/agy/1.2.3/bin/agy',
            }
            for launcher in launchers.values():
                launcher.parent.mkdir(parents=True)
                launcher.touch()
            manifest = launchers['claude'].with_name('package.json')
            manifest.write_text(json.dumps({
                'name': '@anthropic-ai/claude-code', 'version': '2.1.314', 'bin': {'claude': './cli.js'}
            }))
            out = io.StringIO()
            locations = {name: str(path) for name, path in launchers.items()}
            with contextlib.redirect_stdout(out), patch('kit.shutil.which', side_effect=locations.get):
                self.assertEqual(kit.doctor(), 0)
            versions = json.loads(out.getvalue())['harness_versions']
            self.assertEqual(versions, {
                'claude': {'version': '2.1.314', 'source': 'npm-manifest', 'status': 'observed'},
                'codex': {'version': '0.162.1', 'source': 'codex-standalone-layout', 'status': 'observed'},
                'agy': {'version': '1.2.3', 'source': 'mise-install-layout', 'status': 'observed'},
            })
            manifest.write_text(json.dumps({
                'name': '@anthropic-ai/claude-code', 'version': '2.1.314', 'bin': {'claude': './wrong.js'}
            }))
            versions = kit.observe_versions({'claude': locations['claude']})
            self.assertEqual(versions['claude'], {'version': None, 'source': None, 'status': 'unknown'})
            self.assertEqual(versions['agy']['status'], 'not_found')


def record(arm):
    return dict(schema_version=1,experiment_id='pilot',case_id='a',pair_id='p',arm=arm,changed_axis='micro',base_revision='fixture-v1',input_sha256='a'*64,acceptance_sha256='b'*64,
        environment={k:('new' if k=='micro' and arm=='candidate' else 'old') for k in evaluate.AXES},
        criteria={'AC-01':{'status':'PASS','evidence':'test output reference'}},billing_verified=True,extra_charge=False,controls_preserved=True,regressions=0,
        metrics={'elapsed_seconds':5 if arm=='candidate' else 10},usage={'delta':None})

class EvaluationTest(unittest.TestCase):
    def test_matched_summary(self):
        result=evaluate.summarize([record('baseline'),record('candidate')]); group=result['groups'][0]
        self.assertEqual(group['candidate_qualified'],1); self.assertEqual(group['paired_metric_deltas']['elapsed_seconds']['median_candidate_minus_baseline'],-5)
        self.assertTrue(group['pilot_only']); self.assertEqual(group['decision'],'human-review-required')
    def test_missing_billing_fails_qualification(self):
        r=record('candidate'); r['billing_verified']=None; self.assertFalse(evaluate.qualified(r))
    def test_unknown_criteria(self):
        r=record('candidate'); r['criteria']['AC-01']['status']='UNVERIFIED'; self.assertFalse(evaluate.qualified(r))
    def test_mismatched_pair(self):
        r=record('candidate'); r['environment']['model']='different'
        result=evaluate.summarize([record('baseline'),r]); self.assertFalse(result['groups']); self.assertEqual(len(result['excluded_pairs']),1)
    def test_duplicate(self):
        with self.assertRaises(ValueError): evaluate.summarize([record('candidate'),record('candidate')])
    def test_missing_pair(self):
        self.assertEqual(len(evaluate.summarize([record('candidate')])['excluded_pairs']),1)

class ReleaseTest(unittest.TestCase):
    def test_no_network_default(self):
        with contextlib.redirect_stdout(io.StringIO()), patch.object(releases.urllib.request,'urlopen') as fetch:
            self.assertEqual(releases.run(),0); fetch.assert_not_called()
    def test_diff_and_preserve_partial(self):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
            root=Path(d); (root/'config').mkdir(); (root/'config/sources.json').write_text(json.dumps({'github_repositories':['a/b','c/d']}))
            data={'tag_name':'v1','id':1}; releases.run(root,True,lambda repo:data)
            def fetch(repo):
                if repo=='a/b': return {'tag_name':'v2','id':2}
                raise OSError('mock failure')
            self.assertEqual(releases.run(root,True,fetch),2)
            actual=json.loads((root/'.state/releases.json').read_text())['releases']; self.assertEqual(actual['a/b']['tag_name'],'v2'); self.assertEqual(actual['c/d']['tag_name'],'v1')
            self.assertEqual(len(releases.compare({'a/b':data},actual)),2)

if __name__=='__main__': unittest.main()
