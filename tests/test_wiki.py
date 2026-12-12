import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import check_wiki
import kit


class WikiTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name).resolve()
        subprocess.run(['git', 'init', '-q', str(self.project)], check=True)
        with contextlib.redirect_stdout(io.StringIO()):
            kit.init_project(self.project, True)
        self.index = self.project / 'wiki/index.md'

    def test_read_only_and_preserves_project_observation(self):
        lesson = self.project / 'wiki/lessons.md'
        lesson.write_text('v1 only, observed 2026-06-20, private-fixture-734')
        with contextlib.redirect_stdout(io.StringIO()):
            kit.init_project(self.project, True)
        self.assertTrue(all(check_wiki.check([self.project])))
        self.assertIn('private-fixture-734', lesson.read_text())
        self.assertNotIn('private-fixture-734', (ROOT / 'wiki/index.md').read_text())

    def test_missing_link(self):
        self.index.write_text(self.index.read_text() + '[missing](gone.md)')
        with self.assertRaisesRegex(ValueError, 'Broken'):
            check_wiki.check([self.project])

    def test_unindexed_page(self):
        self.index.write_text('# Index')
        with self.assertRaisesRegex(ValueError, 'missing from index'):
            check_wiki.check([self.project])

    def test_cross_project_symlink(self):
        with tempfile.TemporaryDirectory() as second:
            other = Path(second) / 'private.md'
            other.write_text('private')
            (self.index.parent / 'alias.md').symlink_to(other)
            self.index.write_text(self.index.read_text() + '[alias](alias.md)')
            with self.assertRaisesRegex(ValueError, 'out-of-scope'):
                check_wiki.check([self.project])

    def test_wrong_global(self):
        local = self.project / '.agent-env/local.json'
        config = json.loads(local.read_text())
        config['global_wiki'] = str(self.project / 'wiki')
        local.write_text(json.dumps(config))
        with self.assertRaisesRegex(ValueError, 'Wrong Global'):
            check_wiki.check([self.project])

    def test_private_sources_exposed(self):
        (self.project / 'raw/.gitignore').write_text('!private/\n!private/probe\n')
        with self.assertRaisesRegex(ValueError, 'Not ignored'):
            check_wiki.check([self.project])
