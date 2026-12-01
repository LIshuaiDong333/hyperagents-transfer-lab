import unittest
from unittest.mock import patch

from hyperlab import experiment
from hyperlab.experiment import ARMS, BUDGET, Meta, growth, one_run, transplant
from hyperlab.tasks import Case, apply, cases, measure, predict, stream


class Tasks(unittest.TestCase):
    def test_distinct_objectives(self):
        policy = ("width", "case", "prefix", "separators", "space")
        raw = "id: GLASS–BOX ２"
        self.assertEqual(apply(policy, raw), "glass box 2")
        record = Case("x", raw, "Glass box 2", ("Paper box 2", "Glass box 2"))
        self.assertEqual(predict(policy, record), "Glass box 2")
        self.assertEqual(measure(policy, [record]), (True,))

    def test_disjoint_partitions_and_reproducible_inputs(self):
        for domain in ("source", "target"):
            splits = [cases(domain, s, 24, 17) for s in ("train", "validation", "test")]
            for i, part in enumerate(splits):
                for rest in splits[i + 1:]:
                    self.assertTrue({r.answer for r in part}.isdisjoint(r.answer for r in rest))
            self.assertEqual(splits[1], cases(domain, "validation", 24, 17))

    def test_lexical_tie_retains_catalogue_order(self):
        row = Case("r", "OPAL", "Opal", ("opal", "Opal"))
        self.assertEqual(predict(("case",), row), "opal")


class Archive(unittest.TestCase):
    def test_descendant_mean_discount_and_minimum(self):
        nodes = [{"id": i, "parent": parent, "validation": score} for i, (parent, score) in
                 enumerate([(None, .3), (0, .4), (1, .8), (1, .5), (1, .3)])]
        winner, entries = growth(nodes)
        scores = {e["id"]: e["growth"] for e in entries}
        self.assertEqual(set(scores), {0, 1})
        self.assertAlmostEqual(scores[0], (.1*.6 + (.5+.2+.0)*.36) / 4)
        self.assertAlmostEqual(scores[1], ((.4+.1-.1)*.6) / 3)
        self.assertEqual(winner, max(scores, key=scores.get))

    def test_meta_program_self_edits_and_controls_its_proposal(self):
        case = [Case("x", "id: CLAY", "clay")]
        parent = Meta(self_edit=100)
        child_task, child_meta, diff = parent.propose((), case, [False], stream(73), True)
        self.assertNotEqual(child_meta, parent)
        self.assertTrue(diff["meta"])
        self.assertNotEqual(child_task, ())
        wide_task, frozen, diff = Meta(width=2).propose((), case, [False], stream(73), False)
        self.assertEqual(len(wide_task), 2)
        self.assertEqual(frozen, Meta(width=2))
        self.assertEqual(diff["meta"], [])


class Transfer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = one_run(17)

    def test_split_components_and_frozen_target_meta(self):
        r = self.result
        selected = r["source"]["archive"][r["source"]["selected"]]
        for arm, branch in r["arms"].items():
            task, meta = transplant(selected, arm)
            self.assertEqual(tuple(branch["archive"][0]["task"]), task)
            self.assertEqual(len(branch["archive"]), BUDGET["target_proposals"] + 1)
            for node in branch["archive"]:
                self.assertEqual(Meta(**node["meta"]), meta)
                self.assertEqual(node["edit"]["meta"], [])
                if node["id"] > 0:
                    self.assertLess(node["parent"], node["id"])

    def test_source_children_replay_from_recorded_parents(self):
        seed = self.result["seed"]
        rows = experiment.split("source", seed, "train")
        archive = self.result["source"]["archive"]
        for child in archive[1:]:
            parent = archive[child["parent"]]
            task = tuple(parent["task"])
            new_task, new_meta, edit = Meta(**parent["meta"]).propose(
                task, rows, measure(task, rows), stream(seed, "source", child["id"], "proposal"), True)
            self.assertEqual(new_task, tuple(child["task"]))
            self.assertEqual(new_meta, Meta(**child["meta"]))
            self.assertEqual(edit, child["edit"])
        self.assertTrue(any(node["edit"]["meta"] for node in archive))

    def test_validation_winner_and_own_root_test_gain(self):
        for branch in self.result["arms"].values():
            best = max(branch["archive"], key=lambda node: node["validation"])
            self.assertEqual(branch["winner"], best["id"])
            delta = (len(branch["final_pass"]) - len(branch["root_pass"])) / BUDGET["test_n"]
            self.assertAlmostEqual(branch["imp"], delta)
        self.assertEqual(self.result["arms"]["neither"]["root_pass"], self.result["arms"]["meta"]["root_pass"])
        self.assertEqual(self.result["arms"]["task"]["root_pass"], self.result["arms"]["both"]["root_pass"])

    def test_test_set_opened_once_after_all_searches(self):
        log = []
        real_split, real_grow = experiment.split, experiment.grow

        def split(domain, seed, name):
            log.append(("split", domain, name))
            return real_split(domain, seed, name)

        def grow(domain, *args):
            result = real_grow(domain, *args)
            log.append(("finished", domain))
            return result

        with patch.object(experiment, "split", split), patch.object(experiment, "grow", grow):
            one_run(9)
        self.assertEqual(log[-1], ("split", "target", "test"))
        self.assertEqual(log.count(("split", "target", "test")), 1)
        self.assertEqual(log.count(("finished", "target")), len(ARMS))


if __name__ == "__main__":
    unittest.main()
