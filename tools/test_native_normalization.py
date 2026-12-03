#!/usr/bin/env python3
"""Prove encoding/debug normalization does not hide instruction/target edits."""
import ast,re,unittest
from pathlib import Path
scope={'re':re};t=ast.parse((Path(__file__).parent/'verify_final_device_native.py').read_text());t.body=[n for n in t.body if isinstance(n,ast.FunctionDef) and n.name=='normalized'];exec(compile(t,'<actual-normalizer>','exec'),scope);normalize=scope['normalized']

class Tests(unittest.TestCase):
 def test_goto_width_only_and_param_debug_are_not_behavior(self):
  a='.method public x()V\n.param p0, "name"\ngoto :end\n:end\nreturn-void\n.end method'
  b='.method public x()V\ngoto/16 :cond_0\n:cond_0\nreturn-void\n.end method'
  self.assertEqual(normalize(a),normalize(b));self.assertEqual(normalize(b),normalize(b.replace('goto/16','goto/32')))
 def test_constant_call_and_branch_predicate_changes_still_fail(self):
  for a,b in [('const/4 v0, 0x0','const/4 v0, 0x1'),('if-eqz v0, :x','if-nez v0, :x'),('invoke-static {}, Lx;->a()V','invoke-static {}, Lx;->b()V')]:self.assertNotEqual(normalize(a),normalize(b))
 def test_changing_branch_destination_still_fails(self):
  a='goto :a\n:a\nconst/4 v0, 0x0\n:b\nreturn-void'
  self.assertNotEqual(normalize(a),normalize(a.replace('goto :a','goto :b')))

if __name__=='__main__':unittest.main(verbosity=2)
