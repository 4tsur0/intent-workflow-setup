"""Offline consistency tests. Never launch a model or read account data."""
import json
from pathlib import Path
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]


def config(name):
    return json.loads((ROOT / 'config' / name).read_text())


class CodexBaselineTest(unittest.TestCase):
    def test_macro_selection(self):
        macro = {c['id']: c for c in config('candidates.json')['candidates'] if c['axis'] == 'macro'}
        default = config('policy.json')['default_macro']
        self.assertEqual(default, 'orca')
        self.assertEqual(macro[default]['status'], 'adopted')
        self.assertEqual([name for name, row in macro.items() if row['enabled']], [default])
        for name in ('paseo', 'aionui', 'omnigent'):
            self.assertEqual(macro[name]['status'], 'candidate')

    def test_codex_profile(self):
        fragment = tomllib.loads((ROOT/'config/native/codex.config.fragment.toml').read_text())
        profiles = [p for p in config('models.json')['profiles'] if p['harness'] == 'codex']
        defaults = [(p['model'], p['effort']) for p in profiles if p['status'] == 'proposed-default']
        self.assertEqual(defaults, [(fragment['model'], fragment['model_reasoning_effort'])])
        self.assertEqual(fragment['agents']['max_concurrent_threads_per_session'], 4)
        self.assertFalse(fragment['features']['memories'])
        self.assertFalse(fragment['memories']['generate_memories'])
        self.assertFalse(fragment['memories']['use_memories'])
        self.assertEqual(defaults, [('gpt-6.3-astra', 'medium')])
        self.assertEqual({p['model'] for p in profiles if 'astra' in p['model']},
                         {'gpt-6.3-astra'})
        expected = {
            'gpt-6.3-astra': {'low', 'medium', 'high', 'xhigh', 'max', 'ultra', 'persistent'},
            'gpt-6.2-sol': {'low', 'medium', 'xhigh'},
            'gpt-6.1-sol': {'xhigh'},
        }
        for model, efforts in expected.items():
            active = [p['effort'] for p in profiles
                      if p['model'] == model and p['status'] != 'historical']
            self.assertCountEqual(active, efforts)
