"""Reference agreement and paired source-selection controls."""
import unittest

from hyperlab.experiment import ARMS, SEEDS, one_run
from hyperlab.source_selection import replay


class SourceSelectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.branch = replay(SEEDS[0])
        cls.reference = one_run(SEEDS[0])

    def test_reference_archive_and_winners(self):
        chosen = self.branch["selected"]
        self.assertEqual(chosen["reference"], self.reference["source"]["selected"])
        best = max(self.reference["source"]["archive"], key=lambda node: node["validation"])
        self.assertEqual(chosen["validation"], best["id"])
        node = self.branch["nodes"][str(chosen["reference"])]
        for arm in ARMS:
            original = self.reference["arms"][arm]
            self.assertEqual(node["arms"][arm]["champion"], original["winner"])
            self.assertEqual(node["arms"][arm]["initial"], len(original["root_pass"]))
            self.assertEqual(node["arms"][arm]["final"], len(original["final_pass"]))

    def test_pristine_controls_and_gains(self):
        root = self.branch["nodes"][str(self.branch["selected"]["root"])]["arms"]
        self.assertTrue(all(outcome == root["neither"] for outcome in root.values()))
        for chosen in self.branch["nodes"].values():
            self.assertEqual(chosen["arms"]["neither"], root["neither"])
            for arm in chosen["arms"].values():
                self.assertEqual(arm["gain"], arm["final"] - arm["initial"])
                self.assertGreaterEqual(arm["final"], 0)
                self.assertLessEqual(arm["final"], self.branch["test_count"])
