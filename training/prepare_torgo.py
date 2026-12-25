"""Build a manifest CSV (path,text,speaker,split) from a local TORGO copy.

TORGO layout assumed (VERIFY against your download, it can differ by mirror):
  TORGO/<speaker e.g. F01>/Session<N>/wav_headMic/<id>.wav
  TORGO/<speaker>/Session<N>/prompts/<id>.txt
Dysarthric speakers start with F or M (F01, M03...); controls start with FC / MC.

Usage:
  python prepare_torgo.py --root /data/TORGO --out manifest.csv
Split is by UTTERANCE PROMPT so the test text is unseen in training for each speaker:
  prompts are hashed; ~20% become test, ~10% dev, rest train.
"""
import argparse
import csv
import hashlib
import re
from pathlib import Path


def bucket(text: str) -> str:
    h = int(hashlib.md5(text.lower().encode()).hexdigest(), 16) % 10
    return "test" if h < 2 else "dev" if h == 2 else "train"


def clean(t: str) -> str:
    return re.sub(r"\s+", " ", t.strip().lower())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--out", default="manifest.csv")
    ap.add_argument("--mic", default="wav_headMic")
    ap.add_argument("--dysarthric_only", action="store_true", default=True)
    a = ap.parse_args()
    root, rows = Path(a.root), []
    for spk_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        spk = spk_dir.name
        if a.dysarthric_only and spk.startswith(("FC", "MC")):
            continue
        for sess in sorted(spk_dir.glob("Session*")):
            for wav in sorted((sess / a.mic).glob("*.wav")):
                pf = sess / "prompts" / (wav.stem + ".txt")
                if not pf.exists():
                    continue
                text = clean(pf.read_text(errors="ignore"))
                # skip non-speech prompts, image prompts, and instructions in [brackets]
                if not text or text.startswith("[") or "xxx" in text or text.endswith(".jpg"):
                    continue
                rows.append({"path": str(wav), "text": text, "speaker": spk, "split": bucket(text)})
    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["path", "text", "speaker", "split"])
        w.writeheader()
        w.writerows(rows)
    by = {}
    for r in rows:
        by.setdefault(r["speaker"], {}).setdefault(r["split"], 0)
        by[r["speaker"]][r["split"]] += 1
    print(f"{len(rows)} utterances ->", a.out)
    for s, c in by.items():
        print(" ", s, c)


if __name__ == "__main__":
    main()
