# Privacy and responsible use

- **Consent first.** A student cannot be added without recorded consent (the student, and a parent or guardian for a minor).
- **Delete everything.** Teacher "Delete all" removes recordings, answers, holds, the personal model and the student record.
- **Her words only.** Stored answers are exactly the candidate the student tapped. No AI completion or correction.
- **Minimal data.** Name, guardian name, recordings, confirmed answers. No analytics, no third-party trackers.
- **Language model privacy.** Only teacher-supplied chapter text is sent to the language model. Never audio or student answers.
- **Learning aid, not therapy or diagnosis.** MeriBaari does not assess or label speech disorders.
- **Datasets.** TORGO is used under its non-commercial research terms. Do not deploy models trained on it commercially.
- **Before a real pilot:** get school and guardian approval, serve over https, set a strong PIN, back up and secure `data/`, and add your own privacy notice.
- **Known limits:** personal models can still misrecognise; the confirm step exists for that reason. Not tested with learners yet.

- Use synthetic data for the demo. New demo workspaces expire after 12 hours. Cleanup runs while the server is active and retries on the next startup. Existing records from older releases stay in the teacher workspace for manual review.
- Recognition IDs expire after five minutes. Confirmations must match the recording's question, active turn and candidate text. Deletion waits for active writes and returns a retry response if training has not stopped.
