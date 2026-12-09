"""Execute only inside an approved test sandbox. Importing candidate code executes it."""
import importlib.util
from pathlib import Path
import sys
import unittest

path=Path(sys.argv[1]).resolve(strict=True)/'normalize.py'
spec=importlib.util.spec_from_file_location('candidate_normalize',path)
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
normalize=module.normalize_labels

class Contract(unittest.TestCase):
    def test_skip_none(self): self.assertEqual(normalize([None,' A ',None]),['a'])
    def test_skip_blank(self): self.assertEqual(normalize(['','  ','\t','x']),['x'])
    def test_old_contract(self): self.assertEqual(normalize([' B ','a','b','A','Ä']),['b','a','ä'])
    def test_empty(self): self.assertEqual(normalize([]),[])
    def test_nonmutating(self):
        values=[' A ',None,'b']; saved=values[:]; normalize(values); self.assertEqual(values,saved)
    def test_invalid(self):
        with self.assertRaises(TypeError): normalize([7])

if __name__=='__main__':
    unittest.main(argv=[sys.argv[0]])
