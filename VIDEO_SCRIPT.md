# MeriBaari demo video script (target 4 min, MP4, under 100 MB)

Record your screen with OBS Studio or Windows Game Bar. Speak calmly. Do not show anything you have not actually run.

**0:00–0:35 Why Dysarthria & Story (slides 1–3).** "Difficulty speaking is not difficulty thinking. Students with dysarthria — often linked to cerebral palsy — know the answer, but mainstream speech AI ignores atypical voices and fast oral classrooms move on before they can be heard. That causes learned silence. This is MeriBaari."

**0:35–1:05 Idea (slides 4–6).** Teach it, speak, confirm, be heard. Then Hold My Turn: "Being understood is not enough if nobody waits." Briefly highlight the accessible UI and architecture (slides 6–8).

**1:00–2:15 Live app (side-by-side `/` Student & `/teacher` Teacher Portal).**
1. Open the school landing page on `/` briefly, then show Student Studio and Teacher Command Center side by side.
2. Student taps **Hear question**, then taps **Hold my turn**.
3. Teacher Portal immediately pops a pulsing live alert: *"Asha has something to say."* Teacher clicks **I am holding their turn** — student screen turns emerald live via SSE: *"Your teacher is holding your turn — take your time!"*
4. Student taps **Speak** (show live 15-bar voice waveform & timer), answers, taps **Stop**. Numbered candidates appear.
5. Show **"None of these, try again"** first — say: *"Nothing is spoken or saved until she taps."*
6. Speak again, tap the right candidate — it is read aloud, teacher's Confirmed Answers timeline and KPI counters update live, and the alert clears.
7. Briefly show Consent-first onboarding (Pass modal) and One-click **Delete all**.
*If recording in demo mode, say clearly: "Live UI recognition here is scripted demo mode; next are our real Whisper + LoRA benchmark results on TORGO."*

**2:15–3:30 Real TORGO Results (slides 9–10).**
- "We trained **52 independent LoRA adapters** across **all 8 dysarthric TORGO speakers** (2,880 valid utterances) on `openai/whisper-base.en` — adapting just **0.40% of parameters** on a **6 GB laptop GPU**, with strict prompt-grouped splits so test sentences are never seen in training."
- "At the balanced common size of **75 utterances**, speaker-macro WER dropped nearly in half: from **97.19% down to 48.66%** — a **49.9% relative reduction** — and CER dropped **48.9%** (63.39% to 32.39%)."
- "44 of 52 adapters improved WER, and at each speaker's largest subset, **all 8 of 8 speakers improved** — with huge gains where generic Whisper failed hardest (`M01`: 271% → 64%, `M05`: 109% → 34%, `F01`: 95% → 47% in under 2 minutes of speech)."
- **Real held-out before/after transcripts (`M05`, unseen test prompts):**
  - *"The box contained three sweaters."* → General heard *"The box contains three few letters"* → Personalised LoRA got **"The box contained three sweaters."** (0% WER).
  - *"I looked up and noticed two old men."* → General heard *"I licked up and looked at the old men."* → Personalised LoRA got **"I looked up and noticed two old men."** (0% WER).
- **Honest failure cases & root-cause diagnosis:** "We also inspected our failures: `M03` (8.5% general WER) degraded at just 10 clips, `F03` needed 100+ clips, and `F04`'s 395% CER spike came from 2 non-speech `xxx` clips hitting a 130-token greedy repetition loop (`singsingsing...`). That proves why MeriBaari keeps a general-model fallback AND requires the student to tap and confirm every answer."

**3:30–4:00 Responsible AI, Scaling & Close (slides 11–13).** Her words only, guardian consent, one-click erasure (disk + DB + RAM), `~1.2 MB` per student adapter with LRU hot-swapping on 1 shared base model, learning aid not therapy. Close: *"When a student has something to say, the classroom should wait, listen and understand."*
