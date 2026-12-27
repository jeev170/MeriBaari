"""Compare an unchanged baseline and a trained adapter on identical held-out rows."""
import argparse
import json
from pathlib import Path
from common import MODEL, load_plan, normalise, select, write_json

def score(refs, hyps):
    import jiwer
    refs, hyps = [normalise(x) for x in refs], [normalise(x) for x in hyps]
    return {"wer": jiwer.wer(refs, hyps), "cer": jiwer.cer(refs, hyps)}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest", required=True)
    p.add_argument("--speaker", required=True)
    p.add_argument("--split", required=True)
    p.add_argument("--adapter", required=True, help="Training run directory")
    p.add_argument("--out", required=True)
    p.add_argument("--device", choices=["auto", "cpu", "cuda"], default="auto")
    p.add_argument("--partition", choices=["test", "validation"], default="test")
    a = p.parse_args()
    plan, lookup = load_plan(a.manifest, a.speaker, a.split)
    run = Path(a.adapter)
    if not (run / "completed.json").is_file():
        raise ValueError("Training run did not complete")
    config = json.loads((run / "run_config.json").read_text(encoding="utf-8"))
    if config["split"] != plan or config["model"] != MODEL:
        raise ValueError("Adapter was trained from a different split or model")
    smoke = config["smoke"]
    if smoke and a.partition != "validation":
        raise ValueError("Smoke runs must not access the test set")
    rows = select(plan, lookup, a.partition)
    if smoke:
        rows = rows[:2]
    best = json.loads((run / "best_checkpoint.json").read_text(encoding="utf-8"))
    checkpoint = run / best["checkpoint"]
    if Path(a.out).exists():
        raise FileExistsError(f"Refusing to overwrite results: {a.out}")
    import torch
    from peft import PeftModel
    from audio_model import device_for, load_base, features, amp
    device = device_for(a.device)
    proc, base = load_base()
    base.to(device).eval()
    def predict(model):
        output = []
        with torch.inference_mode():
            for i, row in enumerate(rows, 1):
                batch = features(proc, [row], device)
                with amp(device):
                    ids = model.generate(**batch, max_new_tokens=128, num_beams=1, do_sample=False)
                output.append(proc.tokenizer.decode(ids[0], skip_special_tokens=True))
                print(f"Decoded {i}/{len(rows)}", flush=True)
        return output
    general = predict(base)
    # The wrapper injects adapters into the same model; general predictions are already saved in memory.
    personal = PeftModel.from_pretrained(base, checkpoint).to(device).eval()
    adapted = predict(personal.get_base_model())
    refs = [row["text"] for row in rows]
    g, h = score(refs, general), score(refs, adapted)
    result = {"speaker": a.speaker, "model": MODEL, "partition": a.partition, "smoke": smoke,
              "n_train": len(config["train_ids"]), "train_seconds": config["train_seconds"],
              "n_eval": len(rows), "eval_ids": [row["utterance_id"] for row in rows],
              "split_digest": plan["manifest_digest"], "seed": plan["seed"], "best_epoch": best["epoch"],
              "wer_general": g["wer"], "wer_personalised": h["wer"],
              "cer_general": g["cer"], "cer_personalised": h["cer"],
              "wer_absolute_reduction": g["wer"] - h["wer"]}
    write_json(a.out, result)
    print(json.dumps(result, indent=2), flush=True)

if __name__ == "__main__":
    main()
