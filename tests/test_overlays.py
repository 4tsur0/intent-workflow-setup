import unittest, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from install_overlays import merge, START
class MergeTest(unittest.TestCase):
 def test_idempotent(self):
  a=merge('existing security rules','new policy'); self.assertEqual(a,merge(a,'new policy')); self.assertIn('existing security rules',a)
 def test_replace(self):
  a=merge(merge('old','a'),'b'); self.assertEqual(a.count(START),1); self.assertIn('\nb\n',a)
 def test_invalid(self):
  with self.assertRaises(ValueError): merge(START,'x')
if __name__=='__main__': unittest.main()
