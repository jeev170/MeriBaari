# Evaluation plan (what to run, what to report)

1. Get TORGO (non-commercial research terms). `python training/prepare_torgo.py --root <TORGO> --out manifest.csv`
   (check the folder layout assumption in the script against your copy).
2. Per speaker, train at 25/50/100/200 utterances and evaluate on held-out prompts:
   `training/finetune_whisper_lora.py` then `training/evaluate.py` (or run `MeriBaari_Colab.ipynb`).
3. Report word error rate, general vs personalised, by speaker severity, plus the data-size curve.
4. Report speakers where it does **not** improve.
5. State clearly: this measures recognition on a public English dataset, not classroom learning. Hold My Turn
   is a working feature whose usefulness is untested with learners; the app's attempts/time metrics are for a future pilot.
