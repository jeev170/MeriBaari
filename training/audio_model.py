"""Whisper model and audio helpers, shared by training/evaluation."""
import numpy as np
import torch
import soundfile as sf
from transformers import WhisperProcessor, WhisperForConditionalGeneration
from common import MODEL

def device_for(name):
    if name == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable. Select the CUDA-enabled Python kernel.")
    return torch.device("cuda" if name == "cuda" or (name == "auto" and torch.cuda.is_available()) else "cpu")

def audio(row):
    try:
        values, rate = sf.read(row["audio"], dtype="float32", always_2d=True)
        values = values.mean(axis=1)
        if rate != 16000:
            import librosa
            values = librosa.resample(values, orig_sr=rate, target_sr=16000)
        if not len(values) or not np.isfinite(values).all():
            raise ValueError("Empty or nonfinite audio")
        if len(values) > 480000:
            raise ValueError("Audio exceeds Whisper's 30 second input")
        return values
    except Exception as exc:
        raise RuntimeError(f"Unable to decode {row['utterance_id']}: {row['audio']}") from exc

def load_base():
    proc = WhisperProcessor.from_pretrained(MODEL)
    model = WhisperForConditionalGeneration.from_pretrained(MODEL)
    return proc, model

def features(proc, rows, device):
    batch = proc.feature_extractor([audio(r) for r in rows], sampling_rate=16000,
                                   return_tensors="pt", return_attention_mask=True)
    return {k: v.to(device) for k, v in batch.items() if k in ("input_features", "attention_mask")}

def batch_for_loss(proc, model, rows, device):
    batch = features(proc, rows, device)
    token = proc.tokenizer([r["text"] for r in rows], padding=True, return_tensors="pt")
    labels = token.input_ids.masked_fill(token.attention_mask.ne(1), -100)
    if (labels[:, 0] == model.config.decoder_start_token_id).all():
        labels = labels[:, 1:]
    if labels.shape[1] > model.config.max_target_positions:
        raise ValueError("Transcript exceeds decoder length limit")
    batch["labels"] = labels.to(device)
    return batch

def amp(device):
    return torch.autocast(device_type=device.type, dtype=torch.float16, enabled=device.type == "cuda")
