import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'scripts'))
from review import assess
class ReviewTests(unittest.TestCase):
 def test_pass(self): self.assertTrue(assess({'criteria':[{'id':'AC1','status':'PASS','evidence':'test'}],'blocking_findings':[]},['AC1']))
 def test_unverified(self): self.assertFalse(assess({'criteria':[{'id':'AC1','status':'UNVERIFIED','evidence':'none'}],'blocking_findings':[]},['AC1']))
 def test_missing(self): self.assertFalse(assess({'criteria':[],'blocking_findings':[]},['AC1']))
 def test_blocker(self): self.assertFalse(assess({'criteria':[{'id':'AC1','status':'PASS','evidence':'test'}],'blocking_findings':['bad']},['AC1']))
