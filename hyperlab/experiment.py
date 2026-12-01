"""Archive evolution and transplant evaluation for a finite pair of editable programs."""
from collections import Counter
from dataclasses import asdict, dataclass, replace
from functools import lru_cache
import math
from statistics import mean, median

from .tasks import OPS, apply, cases, cues, measure, predict, stream


SEEDS = (17, 31, 47, 61, 79)
ARMS = ("neither", "task", "meta", "both")
BUDGET = dict(source_proposals=32, target_proposals=16, train_n=48, validation_n=48, test_n=96)
RANKERS = ("uniform", "failures", "contrast")


@dataclass(frozen=True)
class Meta:
    ranking: str = "uniform"
    width: int = 1
    self_edit: int = 50

    def propose(self, policy, rows, correct, rng, editable):
        """Execute this parent's editable proposal program on its training feedback."""
        weights = {op: 1.0 for op in OPS}
        if self.ranking != "uniform":
            positives, negatives = Counter(), Counter()
            for row, ok in zip(rows, correct):
                features = cues(apply(policy, row.query))
                (positives if ok else negatives).update(k for k, v in features.items() if v)
            failures = len(rows) - sum(correct)
            for op in OPS:
                fail_frequency = negatives[op] / max(1, failures)
                pass_frequency = positives[op] / max(1, sum(correct))
                support = fail_frequency if self.ranking == "failures" else fail_frequency - pass_frequency
                weights[op] = 0.3 + max(0., support) * 5
        toggled = []
        for _ in range(self.width):
            options = list(weights)
            op = rng.choices(options, weights=list(weights.values()))[0]
            toggled.append(op)
            del weights[op]
        next_policy = tuple(op for op in OPS if (op in policy) != (op in toggled))
        # A meta program's self_edit field controls its own rewrite frequency.
        # No self rewrites are requested during a target-domain transfer.
        replacement, meta_diff = self, []
        if editable and rng.randrange(100) < self.self_edit:
            field = rng.choice(("ranking", "width", "self_edit"))
            choices = {"ranking": RANKERS, "width": (1, 2), "self_edit": (25, 50, 75)}[field]
            old = getattr(self, field)
            new = rng.choice([value for value in choices if value != old])
            replacement = replace(self, **{field: new})
            meta_diff.append(f"{field}: {old} -> {new}")
        task_diff = [("remove " if op in policy else "add ") + op for op in toggled]
        return next_policy, replacement, {"task": task_diff, "meta": meta_diff}


def pick_parent(archive, rng):
    scores = [n["validation"] for n in archive]
    midpoint = mean(sorted(scores, reverse=True)[:3])
    children = Counter(n["parent"] for n in archive[1:])
    weights = [1 / ((1 + math.exp(-10 * (score - midpoint))) * (1 + children[i]))
               for i, score in enumerate(scores)]
    return rng.choices(archive, weights=weights)[0]


def grow(domain, seed, task, meta, steps, editable, train, validation):
    @lru_cache(maxsize=None)
    def scored(policy):
        feedback = measure(policy, train)
        return feedback, mean(feedback), mean(measure(policy, validation))

    def entry(policy, proposer, idx, parent, edit):
        _, score, val = scored(policy)
        return {"id": idx, "parent": parent, "task": list(policy), "meta": asdict(proposer),
                "edit": edit, "train": score, "validation": val}

    archive = [entry(task, meta, 0, None, {"task": [], "meta": []})]
    for step in range(1, steps + 1):
        # Common random numbers: every target arm has the same stream per step and purpose.
        parent = pick_parent(archive, stream(seed, domain, step, "parent"))
        policy = tuple(parent["task"])
        active_meta = Meta(**parent["meta"]) if editable else meta
        feedback, _, _ = scored(policy)
        child, child_meta, edit = active_meta.propose(
            policy, train, feedback, stream(seed, domain, step, "proposal"), editable)
        archive.append(entry(child, child_meta, step, parent["id"], edit))
    return archive


def growth(archive, gamma=0.6):
    totals, counts = Counter(), Counter()
    for node in archive[1:]:
        parent, depth = node["parent"], 1
        while parent is not None:
            counts[parent] += 1
            totals[parent] += (node["validation"] - archive[parent]["validation"]) * gamma ** depth
            parent = archive[parent]["parent"]
            depth += 1
    # IDs are chronological. Exact ties go to the earliest eligible archive node.
    eligible = [{"id": n["id"], "growth": totals[n["id"]] / counts[n["id"]],
                 "descendants": counts[n["id"]]} for n in archive if counts[n["id"]] >= 3]
    if not eligible:
        raise ValueError("Growth selection needs a node with three descendants")
    return max(eligible, key=lambda n: n["growth"])["id"], eligible


def split(domain, seed, name):
    return cases(domain, name, BUDGET[name + "_n"], seed)


def transplant(node, arm):
    if arm not in ARMS:
        raise ValueError("Unknown transfer condition")
    task = tuple(node["task"]) if arm in ("task", "both") else ()
    meta = Meta(**node["meta"]) if arm in ("meta", "both") else Meta()
    return task, meta


def target_search(node, arm, seed, train, validation):
    task, meta = transplant(node, arm)
    archive = grow("target", seed, task, meta, BUDGET["target_proposals"], False, train, validation)
    # Include the unchanged root. Ties retain the earliest candidate.
    winner = max(archive, key=lambda n: n["validation"])["id"]
    return archive, winner


def one_run(seed):
    source = grow("source", seed, (), Meta(), BUDGET["source_proposals"], True,
                  split("source", seed, "train"), split("source", seed, "validation"))
    selected, growth_scores = growth(source)
    train, valid = split("target", seed, "train"), split("target", seed, "validation")
    winners, archives = {}, {}
    for arm in ARMS:
        archives[arm], winners[arm] = target_search(source[selected], arm, seed, train, valid)

    # The held-out test set first comes into existence after all four winners are frozen.
    test = split("target", seed, "test")
    arms = {}
    for arm, archive in archives.items():
        winner = winners[arm]
        root_task, winner_task = tuple(archive[0]["task"]), tuple(archive[winner]["task"])
        root_score, final_score = measure(root_task, test), measure(winner_task, test)
        ids = [row.id for row in test]
        arms[arm] = dict(archive=archive, winner=winner, root_test=mean(root_score),
                         final_test=mean(final_score), imp=(sum(final_score)-sum(root_score))/len(test),
                         root_pass=[i for i, ok in zip(ids, root_score) if ok],
                         final_pass=[i for i, ok in zip(ids, final_score) if ok])
    # Select disagreement examples by a fixed rule after scoring; never feed them back.
    examples = []
    for row in test:
        outputs = {arm: predict(tuple(archives[arm][winners[arm]]["task"]), row) for arm in ARMS}
        if len(set(outputs.values())) > 1 and len(examples) < 2:
            examples.append(dict(id=row.id, query=row.query, choices=list(row.choices),
                                 answer=row.answer, predictions=outputs))
    return {"seed": seed, "source": {"selected": selected, "archive": source, "growth_scores": growth_scores},
            "arms": arms, "examples": examples}


def run(seeds=SEEDS):
    if not seeds or len(set(seeds)) != len(seeds):
        raise ValueError("At least one unique seed is required, without duplicates")
    runs = [one_run(seed) for seed in seeds]
    summary = []
    for arm in ARMS:
        outcomes = [r["arms"][arm] for r in runs]
        summary.append(dict(arm=arm, median_imp=median(r["imp"] for r in outcomes),
                            mean_imp=mean(r["imp"] for r in outcomes),
                            mean_root=mean(r["root_test"] for r in outcomes),
                            mean_final=mean(r["final_test"] for r in outcomes)))
    paired = []
    for label, base, changed in [("meta_at_initial_task", "neither", "meta"),
                                 ("meta_at_transferred_task", "task", "both")]:
        # These contrasts have the same task root; any differences stem from the proposer.
        deltas = [r["arms"][changed]["imp"] - r["arms"][base]["imp"] for r in runs]
        paired.append(dict(contrast=label, base=base, changed=changed, deltas=deltas,
                           mean=mean(deltas), median=median(deltas)))
    return dict(schema_version=1, seeds=list(seeds), budget=BUDGET.copy(), arms=list(ARMS),
                summary=summary, paired_effects=paired, runs=runs)
