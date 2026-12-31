"""Run from the repository root with python -m training.evaluate_app40."""
import argparse
import tempfile
from pathlib import Path

from app import audio
from app.asr import WhisperASR, adapter_dir, has_adapter
from app.trainer import Trainer
from training.common import MODEL, make_plan, normalise, read_manifest, write_json


def main():
    import jiwer
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--speaker", required=True, choices="F01 F03 F04 M01 M02 M03 M04 M05".split())
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Choose a new output path")
    sid = args.speaker
    rows = read_manifest(args.manifest, sid)
    if any(set(r["prompt_key"]) == {"x"} for r in rows):
        parser.error("Use the cleaned manifest generated with --exclude-xxx")
    plan = make_plan(rows, sid)
    lookup = {r["utterance_id"]: r for r in rows}

    def wav(uid):
        return audio.to_wav16k(Path(lookup[uid]["audio"]).read_bytes())

    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        records, ids, seen = [], [], set()
        for uid in plan["train"]:
            row = lookup[uid]
            if row["prompt_key"] in seen:
                continue
            data = wav(uid)
            try:
                audio.check_quality(data)
            except audio.AudioError:
                continue
            seen.add(row["prompt_key"])
            path = root / f"{len(records)}.wav"
            path.write_bytes(data)
            records.append({"prompt": row["text"], "path": str(path)})
            ids.append(uid)
            if len(records) == 40:
                break
        if len(records) != 40:
            raise ValueError("Insufficient distinct eligible recordings")
        engine = WhisperASR(MODEL, "en")
        job = Trainer(root, MODEL, "en", engine).start(sid, records)
        job.thread.join()
        if job.state != "done":
            raise RuntimeError(job.message)
        deployed = has_adapter(root, sid)
        refs, general, actual = [], [], []
        rejected = []
        for uid in plan["test"]:
            data = wav(uid)
            refs.append(lookup[uid]["prompt_key"])
            try:
                audio.check_quality(data)
            except audio.AudioError:
                rejected.append(uid)
                general.append("")
                actual.append("")
                continue
            for use, outputs in [(False, general), (True, actual)]:
                choices = engine.transcribe(data, sid, adapter_dir(root, sid), use_adapter=use)
                outputs.append(normalise(choices[0]["text"]) if choices else "")
        report = dict(speaker=sid, model=MODEL, enrolled=ids, test=plan["test"],
                      rejected_test_ids=rejected, manifest_digest=plan["manifest_digest"],
                      deployed=deployed, decision=job.message)
        for label, outputs in [("general", general), ("app", actual)]:
            report["wer_" + label] = jiwer.wer(refs, outputs)
            report["cer_" + label] = jiwer.cer(refs, outputs)
        write_json(args.out, report)


if __name__ == "__main__":
    main()
