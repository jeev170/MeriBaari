import argparse
import json
from pathlib import Path
from common import load_plan, split_summary

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--manifest", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--speakers", nargs="+", default=["F01", "F03", "F04"])
    a = p.parse_args()
    for speaker in a.speakers:
        plan, lookup = load_plan(a.manifest, speaker, Path(a.out) / (speaker + ".json"))
        print(speaker, json.dumps(split_summary(plan, lookup), indent=2))

if __name__ == "__main__":
    main()
