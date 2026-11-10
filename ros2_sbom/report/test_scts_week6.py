import unittest
from ros2_sbom.report.scts_week6 import score
class Tests(unittest.TestCase):
 def test_reachable(self):
  s=score([{'severity':'critical','confidence':.98}],{'packages':{'p':[{'impact_status':'critical_interface_reachable','impact_score':.9604}]}})
  self.assertAlmostEqual(s['final_scts'],.03176)
 def test_isolated(self):
  s=score([{'severity':'critical','confidence':.98}],{'packages':{'p':[{'impact_status':'verified_not_reachable','impact_score':0}]}})
  self.assertAlmostEqual(s['final_scts'],.608)
 def test_unknown(self):
  s=score([{'severity':'high','confidence':.95}],{'packages':{'p':[{'impact_status':'GRAPH_EVIDENCE_MISSING','impact_score':.5}]}})
  self.assertIsNone(s['impact_trust']);self.assertEqual(s['analysis_status'],'partial')
 def test_negative_weights(self):
  with self.assertRaises(ValueError):score([],{},-.2,1.2)
 def test_missing(self):
  self.assertEqual(score([],{})['analysis_status'],'partial')
if __name__=='__main__':unittest.main()
