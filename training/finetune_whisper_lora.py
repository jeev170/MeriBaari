"""Train a single independent LoRA adapter with fixed split and nested training prefix."""
import argparse
import math
import random
import shutil
import time
from pathlib import Path

from common import MODEL, SEED, load_plan, select, split_summary, write_json

class EarlyStopping:
    """Patience counts consecutive epochs without a strictly lower validation loss."""
    def __init__(self, patience=8):
        if patience < 1:
            raise ValueError("patience must be positive")
        self.patience = patience
        self.best = float("inf")
        self.bad_epochs = 0

    def update(self, score):
        if not math.isfinite(score):
            raise RuntimeError("Nonfinite validation loss")
        improved = score < self.best
        if improved:
            self.best = score
            self.bad_epochs = 0
        else:
            self.bad_epochs += 1
        return improved, self.bad_epochs >= self.patience

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest", required=True)
    p.add_argument("--speaker", required=True)
    p.add_argument("--split", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--max_train", type=int, required=True)
    p.add_argument("--epochs", type=int, default=None, help="Optional epoch cap; omit for patience-only stopping")
    p.add_argument("--patience", type=int, default=8)
    p.add_argument("--batch-size", type=int, default=1)
    p.add_argument("--grad-accum", type=int, default=8)
    p.add_argument("--lr", type=float, default=1e-4)
    p.add_argument("--device", choices=["auto", "cpu", "cuda"], default="auto")
    p.add_argument("--smoke", action="store_true")
    a = p.parse_args()
    if min(a.patience, a.batch_size, a.grad_accum, a.max_train) < 1 or a.lr <= 0 or (a.epochs is not None and a.epochs < 1):
        p.error("Positive training settings required")
    plan, lookup = load_plan(a.manifest, a.speaker, a.split)
    train = select(plan, lookup, "train", a.max_train)
    val = select(plan, lookup, "validation")
    if a.smoke:
        if a.max_train != 2 or a.epochs != 1:
            p.error("Smoke mode requires --max_train 2 --epochs 1")
        val = val[:2]
    out = Path(a.out)
    if out.exists():
        raise FileExistsError(f"Refusing to overwrite run: {out}")
    import numpy as np
    import torch
    from peft import LoraConfig, get_peft_model
    from audio_model import device_for, load_base, batch_for_loss, amp
    random.seed(SEED)
    np.random.seed(SEED)
    torch.manual_seed(SEED)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(SEED)
    device = device_for(a.device)
    proc, base = load_base()
    base.config.use_cache = False
    # Non-reentrant checkpointing works with frozen input layers.
    base.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    model = get_peft_model(base, LoraConfig(r=8, lora_alpha=16, lora_dropout=0.05,
                                          target_modules=["q_proj", "v_proj"], bias="none"))
    model.to(device)
    model.print_trainable_parameters()
    parameters = [x for x in model.parameters() if x.requires_grad]
    optimizer = torch.optim.AdamW(parameters, lr=a.lr, weight_decay=0.01)
    scaler = torch.amp.GradScaler("cuda", enabled=device.type == "cuda")
    out.mkdir(parents=True)
    metadata = {"model": MODEL, "speaker": a.speaker, "split": plan, "train_ids": [r["utterance_id"] for r in train],
                "train_seconds": sum(r["duration"] for r in train), "smoke": a.smoke,
                "settings": vars(a), "lora": {"r": 8, "alpha": 16, "dropout": 0.05, "targets": ["q_proj", "v_proj"]},
                "torch": torch.__version__, "device": str(device), "seed": SEED}
    write_json(out / "run_config.json", metadata)
    history = []
    stopper = EarlyStopping(a.patience)
    best_checkpoint = None
    start = time.monotonic()
    epoch = 0
    while True:
        epoch += 1
        model.train()
        order = list(train)
        random.Random(SEED + epoch).shuffle(order)
        batches = [order[i:i+a.batch_size] for i in range(0, len(order), a.batch_size)]
        total = 0.0
        for i in range(0, len(batches), a.grad_accum):
            window = batches[i:i+a.grad_accum]
            optimizer.zero_grad(set_to_none=True)
            count = sum(len(b) for b in window)
            for group in window:
                batch = batch_for_loss(proc, base, group, device)
                with amp(device):
                    loss = model(**batch).loss
                if not torch.isfinite(loss):
                    raise RuntimeError("Nonfinite training loss")
                scaler.scale(loss * (len(group) / count)).backward()
                total += loss.item() * len(group)
                del batch, loss
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(parameters, 1.0)
            scaler.step(optimizer)
            scaler.update()
            print(f"epoch {epoch} | {min(i+len(window), len(batches))}/{len(batches)} batches", flush=True)
        model.eval()
        val_total = 0.0
        with torch.inference_mode():
            for i in range(0, len(val), a.batch_size):
                group = val[i:i+a.batch_size]
                with amp(device):
                    loss = model(**batch_for_loss(proc, base, group, device)).loss
                val_total += loss.item() * len(group)
        score = val_total / len(val)
        if not math.isfinite(score):
            raise RuntimeError("Nonfinite validation loss")
        improved, should_stop = stopper.update(score)
        entry = {"epoch": epoch, "train_loss": total / len(train), "validation_loss": score,
                 "best_validation_loss": stopper.best, "epochs_without_improvement": stopper.bad_epochs}
        history.append(entry)
        if improved:
            checkpoint = out / f"epoch_{epoch:02d}"
            model.save_pretrained(checkpoint, safe_serialization=True)
            write_json(out / "best_checkpoint.json", {"checkpoint": checkpoint.name, "epoch": epoch, "validation_loss": score})
            # New best is saved and pointer written before deleting the previous best.
            if best_checkpoint is not None:
                shutil.rmtree(best_checkpoint)
            best_checkpoint = checkpoint
        write_json(out / "history.json", history)
        print(entry, flush=True)
        if a.epochs is not None and epoch >= a.epochs:
            reason = "epoch_cap"
            break
        if should_stop:
            reason = "early_stopping"
            print(f"Early stopping at epoch {epoch}: no validation loss improvement for {a.patience} consecutive epochs.", flush=True)
            break
    write_json(out / "completed.json", {"epochs": epoch, "stop_reason": reason,
                "patience": a.patience, "best_validation_loss": stopper.best,
                "elapsed_seconds": time.monotonic() - start})
    print(f"Training completed: {out}", flush=True)

if __name__ == "__main__":
    main()
