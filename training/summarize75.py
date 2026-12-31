"""Paired bootstrap across speakers, with equal weight per speaker."""
import csv
import random
from pathlib import Path
from statistics import mean, median


def summary():
    path = Path(__file__).resolve().parents[1] / "results" / "aggregate_metrics.csv"
    with path.open(newline="") as source:
        rows = [r for r in csv.DictReader(source) if r["n_train"] == "75"]
    if len(rows) != 8 or len({r["speaker"] for r in rows}) != 8:
        raise ValueError("Expected one observation for each of eight speakers")
    gains = [100 * (float(r["wer_general"]) - float(r["wer_personalised"])) for r in rows]
    rng = random.Random(42)
    reps = sorted(mean(rng.choices(gains, k=len(gains))) for _ in range(20000))
    return (f"Mean WER decrease {mean(gains):.2f} percentage points, "
            f"median {median(gains):.2f}, 95% bootstrap interval for the mean "
            f"[{reps[500]:.2f}, {reps[19499]:.2f}].")


if __name__ == "__main__":
    print(summary())
