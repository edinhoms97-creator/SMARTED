#!/usr/bin/env python3
"""Re-run the unchanged native AdMob live return tests on the signed candidate.
The two old patch-introduction tests are replaced by exact preservation audit.
"""
import sys,unittest
from test_live_admob_dismiss import DismissTests
excluded={'test_vod_and_vast_functions_preserved_exactly','test_native_hook_is_after_original_release_and_no_other_method_change'}
names=[n for n in unittest.defaultTestLoader.getTestCaseNames(DismissTests) if n not in excluded]
assert len(names)==18
result=unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(DismissTests(n) for n in names))
sys.exit(0 if result.wasSuccessful() else 1)
