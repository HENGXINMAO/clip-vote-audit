"""Audit a paired video review CSV without reading or uploading any media."""

import argparse
import csv
import json
import random
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean, median


def votes(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = csv.DictReader(f, strict=True)
        expected = ["clip", "rater", "left", "right", "mos_left", "mos_right", "pick"]
        if not rows.fieldnames or sorted(rows.fieldnames) != sorted(expected):
            raise ValueError("expected columns " + ", ".join(expected))
        for n, row in enumerate(rows, 2):
            if None in row or not all(v and v.strip() for v in row.values()):
                raise ValueError(f"row {n} needs exactly seven nonblank values")
            yield {k: v.strip() for k, v in row.items()}


def interval(deltas, seed=42, rounds=2000):
    """Resample whole clips, keeping the ratings inside each clip together."""
    if len(deltas) < 2:
        return None
    rng = random.Random(seed)
    samples = sorted(fmean(rng.choices(deltas, k=len(deltas))) for _ in range(rounds))
    return [samples[int(rounds * 0.025)], samples[int(rounds * 0.975) - 1]]


def analyze(rows, candidate, minimum=3, *, check_order=False):
    if minimum < 1:
        raise ValueError("minimum raters must be positive")
    groups = defaultdict(dict)
    positions = defaultdict(Counter)
    reference = None
    for n, row in enumerate(rows, 2):
        pair = [row["left"], row["right"]]
        if pair.count(candidate) != 1:
            raise ValueError(f"row {n} must compare {candidate} with another version")
        target = pair.index(candidate)
        other = pair[1 - target]
        if reference is not None and reference != other:
            raise ValueError(f"row {n} mixes baselines")
        reference = other
        scores = [row["mos_left"], row["mos_right"]]
        if not all(str(score) in ("1", "2", "3", "4", "5") for score in scores):
            raise ValueError(f"row {n} needs two integer ratings from 1 to 5")
        pick = row["pick"]
        if pick not in ("L", "R", "="):
            raise ValueError(f"row {n} expects L, R or =")
        decision = "S" if pick == "=" else ("G" if pick == "LR"[target] else "B")
        raters = groups[row["clip"]]
        if row["rater"] in raters:
            raise ValueError(f"duplicate rater for clip at row {n}")
        raters[row["rater"]] = (int(scores[target]), int(scores[1 - target]), decision)
        if check_order:
            positions[row["clip"]]["LR"[target], decision] += 1
    if not groups:
        raise ValueError("no ratings found")
    results = []
    for clip, team in sorted(groups.items()):
        new, old, decisions = zip(*team.values())
        counts = Counter(decisions)
        # Fraction of distinct reviewer pairs that agreed, including explicit ties.
        size = len(team)
        agreement = (
            sum(x * (x - 1) for x in counts.values()) / (size * (size - 1))
            if size > 1
            else None
        )
        delta = fmean(a - b for a, b in zip(new, old))
        flags = []
        if size < minimum:
            flags.append("under_reviewed")
        if counts["G"] and counts["B"]:
            flags.append("split_vote")
        if delta < 0:
            flags.append("lower_mos")
        results.append(
            {
                "clip": clip,
                "raters": size,
                "mos": fmean(new),
                "baseline_mos": fmean(old),
                "delta": delta,
                "gsb": {k: counts[k] for k in "GSB"},
                "agreement": agreement,
                "flags": flags,
            }
        )
    passed = [x for x in results if x["raters"] >= minimum]
    summary = None
    if passed:
        changes = [x["delta"] for x in passed]
        summary = {
            "clips": len(passed),
            "mean_delta": fmean(changes),
            "median_delta": median(changes),
            "paired_bootstrap_95": interval(changes),
            "preference": {
                k: fmean(x["gsb"][k] / x["raters"] for x in passed) for k in "GSB"
            },
        }
    report = {
        "candidate": candidate,
        "reference": reference,
        "summary": summary,
        "clips": results,
    }
    if check_order:
        for item in results:
            panel = positions[item["clip"]]
            item["candidate_side"] = {
                side: {key: panel[side, key] for key in "GSB"} for side in "LR"
            }
        report["one_sided_clips"] = [
            item["clip"]
            for item in passed
            if min(sum(side.values()) for side in item["candidate_side"].values()) == 0
        ]
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--minimum", type=int, default=3)
    parser.add_argument(
        "--strict", action="store_true", help="exit 1 on any review flag"
    )
    parser.add_argument(
        "--check-order",
        action="store_true",
        help="show votes by candidate side and list one-sided qualifying clips",
    )
    args = parser.parse_args()
    try:
        result = analyze(
            votes(args.csv), args.candidate, args.minimum, check_order=args.check_order
        )
    except (ValueError, OSError, csv.Error) as err:
        parser.error(str(err))
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return int(args.strict and any(c["flags"] for c in result["clips"]))


if __name__ == "__main__":
    raise SystemExit(main())
