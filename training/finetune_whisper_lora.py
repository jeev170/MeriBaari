"""Research script: personalise Whisper for ONE TORGO speaker with LoRA (for evaluation).
The app itself personalises from a student's enrolment recordings via app/trainer.py.

Usage (GPU machine / Colab / Kaggle):
  python finetune_whisper_lora.py --manifest manifest.csv --speaker F01 \
      --out adapters/F01 [--max_train 100] [--model openai/whisper-small]

--max_train limits training utterances: run it at 25/50/100/200 to get the
"how little audio is enough?" curve that evaluate.py plots.
"""
import argparse
from dataclasses import dataclass

import librosa
import pandas as pd
import torch
from peft import LoraConfig, get_peft_model
from transformers import (Seq2SeqTrainer, Seq2SeqTrainingArguments,
                          WhisperForConditionalGeneration, WhisperProcessor)


def load(df, processor):
    items = []
    for r in df.itertuples():
        audio, _ = librosa.load(r.path, sr=16000)
        feats = processor.feature_extractor(audio, sampling_rate=16000).input_features[0]
        labels = processor.tokenizer(r.text).input_ids
        items.append({"input_features": feats, "labels": labels})
    return items


@dataclass
class Collator:
    processor: WhisperProcessor

    def __call__(self, feats):
        batch = self.processor.feature_extractor.pad(
            [{"input_features": f["input_features"]} for f in feats], return_tensors="pt")
        lab = self.processor.tokenizer.pad([{"input_ids": f["labels"]} for f in feats], return_tensors="pt")
        labels = lab["input_ids"].masked_fill(lab.attention_mask.ne(1), -100)
        if (labels[:, 0] == self.processor.tokenizer.bos_token_id).all():
            labels = labels[:, 1:]
        batch["labels"] = labels
        return batch


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--speaker", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="openai/whisper-small")
    ap.add_argument("--max_train", type=int, default=0)
    ap.add_argument("--epochs", type=int, default=8)
    ap.add_argument("--lr", type=float, default=1e-4)
    a = ap.parse_args()

    df = pd.read_csv(a.manifest)
    df = df[(df.speaker == a.speaker) & (df.split == "train")]
    if a.max_train:
        df = df.sample(n=min(a.max_train, len(df)), random_state=0)
    print(f"Training on {len(df)} utterances from {a.speaker}")

    proc = WhisperProcessor.from_pretrained(a.model, language="en", task="transcribe")
    model = WhisperForConditionalGeneration.from_pretrained(a.model)
    model.generation_config.language, model.generation_config.task = "en", "transcribe"
    model.config.forced_decoder_ids = None
    model = get_peft_model(model, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05,
                                             target_modules=["q_proj", "v_proj"]))
    model.print_trainable_parameters()
    model.enable_input_require_grads()

    args = Seq2SeqTrainingArguments(
        output_dir=a.out, per_device_train_batch_size=8, gradient_accumulation_steps=2,
        learning_rate=a.lr, num_train_epochs=a.epochs, warmup_steps=10,
        fp16=torch.cuda.is_available(), logging_steps=10, save_strategy="no",
        remove_unused_columns=False, label_names=["labels"], report_to=[])
    Seq2SeqTrainer(model=model, args=args, train_dataset=load(df, proc),
                   data_collator=Collator(proc)).train()
    model.save_pretrained(a.out)
    proc.save_pretrained(a.out)
    print("Saved adapter to", a.out)


if __name__ == "__main__":
    main()
