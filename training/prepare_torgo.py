
import argparse
import re
from pathlib import Path
from collections import Counter


def clean_transcript(text, exclude_xxx=False):
    text = text.strip()

    # Remove bracketed instructions and annotations
    text = re.sub(r"\[[^\]]*\]", "", text)

    # Remove unnecessary whitespace
    text = re.sub(r"\s+", " ", text).strip()

    # Reject empty or non-lexical transcripts.
    # Historical v1 protocol (used for the published 52-run TORGO benchmark) kept bare 'xxx';
    # pass exclude_xxx=True (--exclude-xxx) for the cleaned v2 protocol.
    if not text or not re.search(r"[A-Za-z]", text):
        return None
    if exclude_xxx and re.fullmatch(r"x+", text, flags=re.IGNORECASE):
        return None

    return text


def prepare_dataset(root, output, mic, exclude_xxx=False):
    import pandas as pd
    import soundfile as sf

    root = Path(root).resolve()
    output = Path(output)

    if not root.is_dir():
        raise FileNotFoundError(root)

    rows = []
    skipped = Counter()

    for wav in sorted(root.rglob(f"{mic}/*.wav")):

        session = wav.parent.parent
        speaker = session.parent.name

        prompt = (
            session / "prompts" / f"{wav.stem}.txt"
        )

        # Check transcript availability
        if not prompt.exists():
            skipped["missing_transcript"] += 1
            continue

        raw_text = prompt.read_text(
            encoding="utf-8",
            errors="replace"
        )

        text = clean_transcript(raw_text, exclude_xxx=exclude_xxx)

        if text is None:
            skipped["invalid_transcript"] += 1
            continue

        # Check audio metadata
        try:
            info = sf.info(str(wav))
            duration = info.duration

        except Exception:
            skipped["unreadable_audio"] += 1
            continue

        # Initial duration filtering
        if not 0.2 <= duration <= 30:
            skipped["invalid_duration"] += 1
            continue

        utterance_id = (
            f"{speaker}_{session.name}_{wav.stem}"
        )

        rows.append({
            "utterance_id": utterance_id,
            "speaker": speaker,
            "session": session.name,
            "audio": str(wav.resolve()),
            "text": text,
            "duration": duration,
            "sample_rate": info.samplerate,
            "microphone": mic
        })

    if not rows:
        raise RuntimeError("No valid audio-transcript pairs found.")

    df = pd.DataFrame(rows)

    df = df.drop_duplicates(
        subset=["utterance_id"]
    )

    output.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    df.to_csv(output, index=False)

    print("\nDATASET PREPARATION COMPLETE")
    print("-" * 40)

    print("Total valid utterances:", len(df))

    print("\nUtterances per speaker:")
    print(df.groupby("speaker").size())

    print("\nAudio duration per speaker (minutes):")
    print(
        (df.groupby("speaker")["duration"].sum() / 60)
        .round(2)
    )

    print("\nSkipped recordings:")
    for reason, count in skipped.items():
        print(f"{reason}: {count}")

    print("\nManifest saved to:")
    print(output.resolve())


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument("--root", required=True)
    parser.add_argument("--out", default="manifest.csv")

    parser.add_argument(
        "--mic",
        default="wav_headMic",
        choices=["wav_headMic", "wav_arrayMic"]
    )
    parser.add_argument(
        "--exclude-xxx",
        action="store_true",
        help="Cleaned v2 protocol: exclude bare 'xxx' unintelligible TORGO placeholders (omit for historical v1 reproduction)."
    )

    args = parser.parse_args()

    prepare_dataset(
        args.root,
        args.out,
        args.mic,
        exclude_xxx=args.exclude_xxx,
    )
