import json, pathlib, tempfile, unittest, sys
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'scripts'))
import handoff
class HandoffTests(unittest.TestCase):
 def test_snapshot_mutation(self):
  with tempfile.TemporaryDirectory() as d:
   root=pathlib.Path(d).resolve(); folder=root/'.workflow/approved';folder.mkdir(parents=True)
   (root/'.workflow/config.json').write_text('{}')
   for f in handoff.FILES:(folder/f).write_text(f)
   a=handoff.snapshot(root);(folder/'spec.md').write_text('changed');self.assertNotEqual(a,handoff.snapshot(root))
 def test_command(self):
  a=handoff.command(pathlib.Path('.'),{'leader_model':'gpt-6.1-sol','leader_effort':'xhigh'});self.assertEqual(a[0],'omx');self.assertIn('$ultragoal',a[-1]);self.assertNotIn('--yolo',a)
 def test_bad_model(self):
  with self.assertRaises(ValueError):handoff.command(pathlib.Path('.'),{'leader_model':'a; bad','leader_effort':'xhigh'})
 def test_missing_key(self):
  with tempfile.TemporaryDirectory() as d:
   with self.assertRaises(ValueError):handoff.check(pathlib.Path(d),pathlib.Path(d)/'missing')
