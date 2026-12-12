import json
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/agent-project-init'


class ProjectInitTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.project = self.base / '新規 project'
        self.project.mkdir()

    def invoke(self, *args, success=True):
        result = subprocess.run([str(SCRIPT), *args], cwd=self.project, text=True,
                                capture_output=True)
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return result.stdout

    def test_minimal_default_and_reapply(self):
        self.assertEqual(len(json.loads(self.invoke())['files']), 7)
        self.assertFalse(list(self.project.iterdir()))
        self.invoke('--apply')
        self.assertEqual({p.name for p in self.project.iterdir()}, {'AGENTS.md','CLAUDE.md','wiki'})
        self.assertEqual((self.project/'CLAUDE.md').read_text().strip(), '@AGENTS.md')
        self.assertIn('wiki/index.md', (self.project/'AGENTS.md').read_text())
        self.invoke('--check')
        (self.project/'wiki/lessons.md').write_text('owned')
        rows = json.loads(self.invoke(str(self.project), '--apply'))['files']
        self.assertEqual({r['action'] for r in rows}, {'keep-existing'})
        self.assertEqual((self.project/'wiki/lessons.md').read_text(), 'owned')

    def test_full_upgrade_and_preservation(self):
        self.invoke('--full', '--apply', success=False)
        self.assertFalse(list(self.project.iterdir()))
        subprocess.run(['git','init','-q'], cwd=self.project, check=True)
        (self.project/'AGENTS.md').write_text('owned')
        self.invoke('--apply')
        self.invoke('--full', '--apply')
        self.invoke('--full', '--check')
        self.assertEqual((self.project/'AGENTS.md').read_text(), 'owned')
        self.assertTrue((self.project/'.agent-env/local.json').is_file())

    def test_unprotected_existing_ignore_stops_before_writing(self):
        subprocess.run(['git', 'init', '-q'], cwd=self.project, check=True)
        folder = self.project / '.agent-env'
        folder.mkdir()
        (folder/'.gitignore').write_text('!local.json\n')
        self.invoke('--full', '--apply', success=False)
        self.assertFalse((folder/'local.json').exists())
        self.assertFalse((self.project/'wiki').exists())

    def test_symlink_and_missing_link(self):
        target = self.base/'outside'
        target.mkdir()
        (self.project/'wiki').symlink_to(target)
        self.invoke('--apply', success=False)
        self.assertFalse(list(target.iterdir()))
        self.assertFalse((self.project/'AGENTS.md').exists())
        (self.project/'wiki').unlink()
        self.invoke('--apply')
        (self.project/'wiki/log.md').unlink()
        self.invoke('--check', success=False)
