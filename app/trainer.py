"""Personalise Whisper for one student from their enrolment recordings (LoRA).

Runs in a background thread. Needs a GPU for practical speed (CPU works but is slow).
Only the small adapter is trained; the base model is untouched.
"""
from __future__ import annotations

from collections import defaultdict
import math
import random
import re
import shutil
import threading
import unicodedata
import wave
from dataclasses import dataclass, field
from pathlib import Path

from .asr import adapter_dir


def _norm_prompt(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "").casefold()
    text = text.replace("’", "'").replace("'", "")
    return " ".join(re.findall(r"[^\W_]+", text, flags=re.UNICODE))


def prompt_grouped_split(items: list[dict], val_ratio: float = 0.15, seed: int = 42) -> tuple[list[dict], list[dict]]:
    """Deterministic prompt-grouped train/val split so identical prompts never leak across partitions."""
    groups: dict[str, list[dict]] = defaultdict(list)
    for it in items:
        groups[_norm_prompt(it.get("prompt", ""))].append(it)
    if len(groups) < 2:
        return list(items), []
    keys = sorted(groups)
    random.Random(seed).shuffle(keys)
    target_val = max(1, round(len(items) * val_ratio))
    val_items: list[dict] = []
    while len(keys) > 1 and (not val_items or len(val_items) < target_val):
        val_items.extend(groups[keys.pop()])
    train_items = [it for k in keys for it in groups[k]]
    return train_items, val_items


@dataclass
class TrainJob:
    student_id: str
    state: str = "queued"  # queued | running | done | failed | cancelled
    message: str = ""
    n_recordings: int = 0
    log: list = field(default_factory=list)
    cancelled: threading.Event = field(default_factory=threading.Event)
    thread: threading.Thread | None = None


def passes_gate(loss, baseline_loss, candidate, baselines):
    """Require lower loss and WER, with no CER or blank-output regression."""
    return (math.isfinite(loss) and math.isfinite(baseline_loss) and loss < baseline_loss
            and bool(baselines) and all(candidate[0] < old[0] and candidate[1] <= old[1]
                                        and candidate[2] <= old[2] for old in baselines))


class Trainer:
    def __init__(self, data_dir: Path, model_id: str, language: str, asr):
        self.data_dir, self.model_id, self.language, self.asr = data_dir, model_id, language, asr
        self.jobs: dict[str, TrainJob] = {}
        self._lock = threading.Lock()

    def status(self, student_id: str) -> dict:
        j = self.jobs.get(student_id)
        return {"state": j.state, "message": j.message, "n": j.n_recordings} if j else {"state": "none", "message": "", "n": 0}

    def start(self, student_id: str, recordings: list[dict]) -> TrainJob:
        with self._lock:
            cur = self.jobs.get(student_id)
            if cur and (cur.state in ("queued", "running") or (cur.thread and cur.thread.is_alive())):
                return cur
            job = TrainJob(student_id, n_recordings=len(recordings))
            self.jobs[student_id] = job
        if getattr(self.asr, "is_demo", True):
            job.state, job.message = "failed", "Personalisation needs real recognition. Start the server with MERIBAARI_ASR=whisper on a machine with a GPU."
            return job
        t = threading.Thread(target=self._run, args=(job, recordings), daemon=True)
        job.thread = t
        t.start()
        return job

    def cancel_and_cleanup(self, student_id: str, timeout: float = 5.0) -> bool:
        """Cancel any active training job for this student and remove adapter + temp checkpoints.
        Returns True only if any active training thread has actually stopped and files are removed.
        """
        with self._lock:
            job = self.jobs.get(student_id)
            if job is not None:
                job.cancelled.set()
                job.state, job.message = "cancelled", "Cancelled because student data was deleted."
        if job is not None and job.thread is not None and job.thread.is_alive():
            job.thread.join(timeout=timeout)
            if job.thread.is_alive():
                return False
        with self._lock:
            self.jobs.pop(student_id, None)
            out = adapter_dir(self.data_dir, student_id)
            tmp = out.with_name(out.name + ".tmp")
            for p in (out, tmp):
                if p.exists():
                    shutil.rmtree(p, ignore_errors=False)
        return True

    def _run(self, job: TrainJob, recordings: list[dict]) -> None:
        tmp = None
        try:
            job.state, job.message = "running", "Preparing recordings"
            import librosa  # noqa: F401  (loaded by dataset builder below)
            import numpy as np
            import torch
            from peft import LoraConfig, get_peft_model
            from transformers import (EarlyStoppingCallback, Seq2SeqTrainer, Seq2SeqTrainingArguments,
                                      TrainerCallback, WhisperForConditionalGeneration, WhisperProcessor)

            class _CancelCallback(TrainerCallback):
                def on_step_end(self, args, state, control, **kwargs):
                    if job.cancelled.is_set():
                        control.should_training_stop = True
                    return control

                def on_epoch_end(self, args, state, control, **kwargs):
                    if job.cancelled.is_set():
                        control.should_training_stop = True
                    return control

            is_multilingual = not self.model_id.endswith(".en")
            proc = (
                WhisperProcessor.from_pretrained(self.model_id, language=self.language, task="transcribe")
                if is_multilingual
                else WhisperProcessor.from_pretrained(self.model_id)
            )
            items = []
            for r in recordings:
                if job.cancelled.is_set():
                    return
                with wave.open(r["path"]) as w:
                    audio = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype("float32") / 32768.0
                feats = proc.feature_extractor(audio, sampling_rate=16000).input_features[0]
                items.append({"path": r["path"], "prompt": r["prompt"], "input_features": feats, "labels": proc.tokenizer(r["prompt"]).input_ids})

            def collate(batch):
                b = proc.feature_extractor.pad([{"input_features": x["input_features"]} for x in batch], return_tensors="pt")
                lab = proc.tokenizer.pad([{"input_ids": x["labels"]} for x in batch], return_tensors="pt")
                labels = lab["input_ids"].masked_fill(lab.attention_mask.ne(1), -100)
                if (labels[:, 0] == model.config.decoder_start_token_id).all():
                    labels = labels[:, 1:]
                b["labels"] = labels
                return b

            job.message = "Training the personal model (prompt-grouped, validation-gated)"
            train_items, val_items = prompt_grouped_split(items, val_ratio=0.15, seed=42)
            if not val_items:
                job.state = "failed"
                job.message = "Training aborted: at least 2 distinct sentences are required for validation."
                return

            model = WhisperForConditionalGeneration.from_pretrained(self.model_id)
            if getattr(model.generation_config, "is_multilingual", is_multilingual):
                model.generation_config.language, model.generation_config.task = self.language, "transcribe"
            model.config.forced_decoder_ids = None
            model = get_peft_model(model, LoraConfig(r=8, lora_alpha=16, lora_dropout=0.05, target_modules=["q_proj", "v_proj"]))
            model.enable_input_require_grads()
            out = adapter_dir(self.data_dir, job.student_id)
            tmp = out.with_name(out.name + ".tmp")
            if tmp.exists():
                shutil.rmtree(tmp, ignore_errors=True)
            args = Seq2SeqTrainingArguments(
                output_dir=str(tmp / "ckpt"), per_device_train_batch_size=4, gradient_accumulation_steps=2,
                learning_rate=1e-4, num_train_epochs=10, warmup_steps=5, fp16=torch.cuda.is_available(),
                logging_steps=5,
                eval_strategy="epoch" if val_items else "no",
                save_strategy="epoch" if val_items else "no",
                save_total_limit=1,
                load_best_model_at_end=bool(val_items),
                metric_for_best_model="eval_loss",
                greater_is_better=False,
                remove_unused_columns=False, label_names=["labels"], report_to=[])
            callbacks = [_CancelCallback()] + ([EarlyStoppingCallback(early_stopping_patience=3)] if val_items else [])
            seq_trainer = Seq2SeqTrainer(
                model=model, args=args, train_dataset=train_items,
                eval_dataset=val_items or None, data_collator=collate, callbacks=callbacks)

            import jiwer
            refs = [_norm_prompt(row["prompt"]) for row in val_items]

            def scores(texts):
                hyps = [_norm_prompt(t) for t in texts]
                return jiwer.wer(refs, hyps), jiwer.cer(refs, hyps), hyps.count("")

            def deployed_scores(personal):
                texts = []
                for row in val_items:
                    if job.cancelled.is_set():
                        raise InterruptedError
                    answers = self.asr.transcribe(Path(row["path"]).read_bytes(), job.student_id,
                                                  out, use_adapter=personal)
                    texts.append(answers[0]["text"] if answers else "")
                return scores(texts)

            baselines = [deployed_scores(False)]
            if (out / "adapter_config.json").is_file():
                baselines.append(deployed_scores(True))

            base_val_loss = None
            if val_items and not job.cancelled.is_set():
                with model.disable_adapter():
                    base_val_loss = float(seq_trainer.evaluate(eval_dataset=val_items)["eval_loss"])

            if job.cancelled.is_set():
                shutil.rmtree(tmp, ignore_errors=True)
                return

            seq_trainer.train()

            if job.cancelled.is_set():
                shutil.rmtree(tmp, ignore_errors=True)
                return

            best_val_loss = None
            if val_items:
                best_val_loss = float(seq_trainer.evaluate(eval_dataset=val_items)["eval_loss"])
                texts = []
                model.eval()
                with torch.inference_mode():
                    for row in val_items:
                        if job.cancelled.is_set():
                            return
                        feats = torch.as_tensor(row["input_features"], device=model.device).unsqueeze(0)
                        options = {"language": self.language, "task": "transcribe"} if is_multilingual else {}
                        ids = model.generate(input_features=feats, num_beams=5, num_return_sequences=3,
                                             no_repeat_ngram_size=3, **options)
                        choices = proc.batch_decode(ids, skip_special_tokens=True)
                        texts.append(next((t for t in choices if t.strip()), ""))
                candidate = scores(texts)
                if not passes_gate(best_val_loss, base_val_loss, candidate, baselines):
                    kept = "existing personal model" if out.exists() else "general model"
                    job.state = "done"
                    job.message = (f"Kept {kept}. Validation checks failed "
                                   f"(candidate WER {candidate[0]:.1%}, general WER {baselines[0][0]:.1%}).")
                    return

            with self._lock:
                if job.cancelled.is_set():
                    shutil.rmtree(tmp, ignore_errors=True)
                    return
                if tmp.exists():
                    shutil.rmtree(tmp / "ckpt", ignore_errors=True)
                model.save_pretrained(str(tmp))
                backup = tmp / "previous"
                if out.exists():
                    out.rename(backup)
                try:
                    tmp.rename(out)
                except OSError:
                    if backup.exists():
                        backup.rename(out)
                    raise
                if (out / "previous").exists():
                    shutil.rmtree(out / "previous")
            # Thread-safely drop any cached older adapter so the new one is loaded on next inference.
            if hasattr(self.asr, "evict_adapter"):
                self.asr.evict_adapter(job.student_id)
            suffix = f" (val loss {base_val_loss:.2f} -> {best_val_loss:.2f})" if best_val_loss is not None else ""
            job.state, job.message = "done", f"Personal model ready{suffix}"
        except Exception as e:  # report to the teacher UI; never crash the server
            if not job.cancelled.is_set():
                job.state, job.message = "failed", f"Training failed: {e}"
        finally:
            if tmp is not None and tmp.exists() and not (tmp / "previous").exists():
                shutil.rmtree(tmp, ignore_errors=True)
