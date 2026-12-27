"""Shared split protocol. This module deliberately needs only the standard library."""
import csv
import hashlib
import json
import random
import re
import unicodedata
from collections import defaultdict
from pathlib import Path

MODEL = "openai/whisper-base.en"
SEED = 42
PROTOCOL = "prompt-group-v1"

def normalise(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    text = text.replace("’", "'").replace("'", "")
    return " ".join(re.findall(r"[^\W_]+", text, flags=re.UNICODE))

def read_manifest(path, speaker):
    path = Path(path).resolve()
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        required = {"utterance_id", "speaker", "session", "audio", "text", "duration", "sample_rate", "microphone"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f"Missing manifest columns: {required - set(reader.fieldnames or [])}")
        rows = []
        seen = set()
        for row in reader:
            if row["speaker"] != speaker:
                continue
            if row["microphone"] != "wav_headMic":
                raise ValueError("Only head microphone data is supported by this protocol.")
            uid = row["utterance_id"]
            if not uid or uid in seen:
                raise ValueError(f"Missing/duplicate utterance ID: {uid}")
            seen.add(uid)
            row["duration"] = float(row["duration"])
            if not 0.2 <= row["duration"] <= 30:
                raise ValueError(f"Invalid duration: {uid}")
            row["prompt_key"] = normalise(row["text"])
            if not row["prompt_key"]:
                raise ValueError(f"Empty normalised text: {uid}")
            audio = Path(row["audio"])
            row["audio"] = str(audio if audio.is_absolute() else path.parent / audio)
            rows.append(row)
    if not rows:
        raise ValueError(f"No rows for speaker {speaker}")
    return sorted(rows, key=lambda row: row["utterance_id"])

def manifest_digest(rows):
    data = [[r[k] for k in ("utterance_id", "speaker", "session", "text", "duration", "sample_rate", "microphone")] for r in rows]
    return hashlib.sha256(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()

def make_plan(rows, speaker, seed=SEED):
    groups = defaultdict(list)
    for r in rows:
        groups[r["prompt_key"]].append(r["utterance_id"])
    if len(groups) < 3:
        raise ValueError("Need at least three distinct normalised prompt groups")
    rng = random.Random(seed)
    keys = sorted(groups)
    rng.shuffle(keys)
    target = max(1, round(len(rows) * 0.1))
    # Reserve at least one group for each remaining partition.
    def take(reserve):
        selected = []
        while len(keys) > reserve and (not selected or len(selected) < target):
            selected.extend(groups[keys.pop()])
        return selected
    test = take(2)
    val = take(1)
    train = [uid for key in keys for uid in groups[key]]
    rng.shuffle(train)
    return {"protocol": PROTOCOL, "speaker": speaker, "seed": seed,
            "manifest_digest": manifest_digest(rows), "train": train,
            "validation": sorted(val), "test": sorted(test)}

def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temp.replace(path)

def load_plan(manifest, speaker, split_path, seed=SEED):
    rows = read_manifest(manifest, speaker)
    expected = make_plan(rows, speaker, seed)
    path = Path(split_path)
    if path.exists():
        saved = json.loads(path.read_text(encoding="utf-8"))
        if saved != expected:
            raise ValueError(f"Split file does not match manifest/protocol/seed: {path}. Use a new run directory.")
    else:
        write_json(path, expected)
    lookup = {r["utterance_id"]: r for r in rows}
    return expected, lookup

def select(plan, lookup, partition, n=None):
    ids = plan[partition]
    if n is not None:
        if n < 1 or n > len(ids):
            raise ValueError(f"Requested {n} examples; {partition} contains {len(ids)}")
        ids = ids[:n]
    return [lookup[i] for i in ids]

def split_summary(plan, lookup):
    return {p: {"utterances": len(plan[p]), "prompt_groups": len({lookup[i]["prompt_key"] for i in plan[p]}),
                "seconds": round(sum(lookup[i]["duration"] for i in plan[p]), 3)}
            for p in ("train", "validation", "test")}
