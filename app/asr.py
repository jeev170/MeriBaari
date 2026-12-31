"""Speech recognition backends.

  demo     Scripted candidates so the interface can be shown without a model.
           It is NOT recognition and the UI says so everywhere it is used.
  whisper  Whisper with an optional per-student LoRA adapter (see training/).
"""
from __future__ import annotations

from collections import OrderedDict
import io
import threading
import wave
from pathlib import Path


def adapter_dir(data_dir: Path, student_id: str) -> Path:
    return data_dir / "adapters" / student_id


def has_adapter(data_dir: Path, student_id: str) -> bool:
    return (adapter_dir(data_dir, student_id) / "adapter_config.json").exists()


class DemoASR:
    name = "demo mode (scripted, not real recognition)"
    is_demo = True

    def evict_adapter(self, student_id: str) -> bool:
        return False

    def transcribe(self, wav: bytes, student_id: str | None = None, adapter: Path | None = None,
                   hint: str = "", use_adapter: bool = True) -> list[dict]:
        base = (hint or "I know the answer").strip().rstrip(".")
        words = base.split()
        near = " ".join(words[:-1] + [words[-1] + "s"]) if words else base
        short = " ".join(words[: max(1, len(words) // 2)])
        out = [{"text": base, "confidence": 0.62}, {"text": near, "confidence": 0.21}, {"text": short, "confidence": 0.09}]
        seen, uniq = set(), []
        for c in out:
            if c["text"].lower() not in seen:
                seen.add(c["text"].lower())
                uniq.append(c)
        return uniq


class WhisperASR:
    is_demo = False

    def __init__(self, model_id: str, language: str, max_loaded_adapters: int = 16):
        import numpy as np  # noqa: F401
        import torch
        from transformers import WhisperForConditionalGeneration, WhisperProcessor

        self.torch, self.language, self.model_id = torch, language, model_id
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.processor = WhisperProcessor.from_pretrained(model_id)
        self.base = WhisperForConditionalGeneration.from_pretrained(model_id).to(self.device).eval()
        self.peft = None  # PeftModel wrapping base once the first adapter is loaded
        self.max_loaded_adapters = max(1, int(max_loaded_adapters))
        self._adapter_lru: OrderedDict[str, None] = OrderedDict()
        self.lock = threading.Lock()
        self.name = f"Whisper ({model_id}) on {self.device}"

    def _adapter_model(self, student_id: str, adapter: Path):
        from peft import PeftModel

        if self.peft is None:
            self.peft = PeftModel.from_pretrained(self.base, str(adapter), adapter_name=student_id).eval()
        elif student_id not in self.peft.peft_config:
            self.peft.load_adapter(str(adapter), adapter_name=student_id)
        self._adapter_lru.pop(student_id, None)
        self._adapter_lru[student_id] = None
        self.peft.set_adapter(student_id)
        while len(self._adapter_lru) > self.max_loaded_adapters:
            evict_id, _ = self._adapter_lru.popitem(last=False)
            if evict_id != student_id and evict_id in self.peft.peft_config:
                self.peft.delete_adapter(evict_id)
        return self.peft

    def evict_adapter(self, student_id: str) -> bool:
        """Thread-safely remove a student's LoRA adapter from RAM/VRAM."""
        with self.lock:
            self._adapter_lru.pop(student_id, None)
            if self.peft is None or student_id not in getattr(self.peft, "peft_config", {}):
                return False
            if len(self.peft.peft_config) <= 1 and hasattr(self.peft, "unload"):
                self.base = self.peft.unload()
                self.peft = None
            else:
                self.peft.delete_adapter(student_id)
                if not self.peft.peft_config:
                    self.peft = None
            return True

    def _is_multilingual(self) -> bool:
        gen_cfg = getattr(self.base, "generation_config", None)
        if gen_cfg is not None and hasattr(gen_cfg, "is_multilingual"):
            return bool(gen_cfg.is_multilingual)
        return not self.model_id.endswith(".en")

    def _decode(self, model, feats, beams=5, n=3) -> list[dict]:
        torch = self.torch
        gen_kwargs = {
            "input_features": feats,
            "num_beams": beams,
            "num_return_sequences": n,
            "no_repeat_ngram_size": 3,
            "output_scores": True,
            "return_dict_in_generate": True,
        }
        if self._is_multilingual():
            gen_kwargs["language"] = self.language
            gen_kwargs["task"] = "transcribe"
        with torch.no_grad():
            out = model.generate(**gen_kwargs)
        texts = self.processor.batch_decode(out.sequences, skip_special_tokens=True)
        scores = out.sequences_scores.exp().tolist() if getattr(out, "sequences_scores", None) is not None else [0.0] * len(texts)
        seen, res = set(), []
        for t, s in zip(texts, scores):
            t = t.strip()
            if t and t.lower() not in seen:
                seen.add(t.lower())
                res.append({"text": t, "confidence": round(float(s), 3)})
        return res

    def transcribe(self, wav: bytes, student_id: str | None = None, adapter: Path | None = None,
                   hint: str = "", use_adapter: bool = True) -> list[dict]:
        import numpy as np

        with wave.open(io.BytesIO(wav)) as w:
            audio = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype("float32") / 32768.0
        feats = self.processor(audio, sampling_rate=16000, return_tensors="pt").input_features.to(self.device)
        with self.lock:
            if use_adapter and student_id and adapter and (adapter / "adapter_config.json").exists():
                return self._decode(self._adapter_model(student_id, adapter), feats)
            if self.peft is not None:
                with self.peft.disable_adapter():
                    return self._decode(self.peft, feats)
            return self._decode(self.base, feats)


def make_asr(mode: str, model_id: str, language: str):
    return WhisperASR(model_id, language) if mode == "whisper" else DemoASR()
