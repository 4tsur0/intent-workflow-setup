import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'scripts'))
from headroom_route import command
class RoutingTest(unittest.TestCase):
 def test_global(self): self.assertEqual(command('global',6767,'codex'),['headroom','init','-g','--port','6767','codex'])
 def test_project(self): self.assertEqual(command('project',8787,'claude'),['headroom','init','--port','8787','claude'])
