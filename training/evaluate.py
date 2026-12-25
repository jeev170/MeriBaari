"""Compare general Whisper vs personalised adapter on HELD-OUT utterances.

Usage:
  python evaluate.py --manifest manifest.csv --speaker F01 --adapter adapters/F01 \
      --out results_F01.json
Reports word error rate (WER) for both models on the speaker's test split.
Run after training at several --max_train sizes (25/50/100/200) and compare.
Test prompts never appear in training (split is by prompt text).
"""
import argparse
import json

import jiwer
import librosa
import pandas as pd
import torch
from peft import PeftModel
from transformers import WhisperForConditionalGeneration, WhisperProcessor


def transcribe(model, proc, paths, device):
    outs = []
    for p in paths:
        audio, _ = librosa.load(p, sr=16000)
        f = proc(audio, sampling_rate=16000, return_tensors="pt").input_features.to(device)
        with torch.no_grad():
            ids = model.generate(input_features=f, language="en", task="transcribe", num_beams=5)
        outs.append(proc.batch_decode(ids, skip_special_tokens=True)[0].strip().lower())
    return outs


def norm(s):
    import re
    return re.sub(r"[^a-z0-9' ]", "", s.lower()).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--speaker", required=True)
    ap.add_argument("--adapter", required=True)
    ap.add_argument("--model", default="openai/whisper-small")
    ap.add_argument("--out", default="results.json")
    a = ap.parse_args()
    dev = "cuda" if torch.cuda.is_available() else "cpu"

    df = pd.read_csv(a.manifest)
    df = df[(df.speaker == a.speaker) & (df.split == "test")]
    refs = [norm(t) for t in df.text]
    proc = WhisperProcessor.from_pretrained(a.model)
    base = WhisperForConditionalGeneration.from_pretrained(a.model).to(dev).eval()
    hyp_base = [norm(h) for h in transcribe(base, proc, df.path, dev)]
    tuned = PeftModel.from_pretrained(base, a.adapter).to(dev).eval()
    hyp_tuned = [norm(h) for h in transcribe(tuned, proc, df.path, dev)]

    res = {"speaker": a.speaker, "n_test": len(refs),
           "wer_general": round(jiwer.wer(refs, hyp_base), 4),
           "wer_personalised": round(jiwer.wer(refs, hyp_tuned), 4),
           "examples": [{"ref": r, "general": b, "personalised": t}
                        for r, b, t in list(zip(refs, hyp_base, hyp_tuned))[:10]]}
    json.dump(res, open(a.out, "w"), indent=2)
    print(json.dumps({k: v for k, v in res.items() if k != "examples"}, indent=2))


if __name__ == "__main__":
    main()
