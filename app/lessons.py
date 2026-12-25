"""Lessons, classroom phrases, and practice-sentence generation.

GenAI step (Round 1: "a language model creates practice sentences from the chapter"):
  - With ANTHROPIC_API_KEY set, a language model writes practice sentences and
    questions from the chapter text.
  - Without a key, a rule-based extractor is used, so the app still works offline.
A teacher always reviews lessons; the model never sees student audio or answers.
"""
from __future__ import annotations

import json
import re
import uuid

import httpx

CORE_PHRASES = [
    "I know the answer.",
    "Please wait, I am ready.",
    "Can you repeat the question?",
    "I have a doubt.",
    "I did not understand.",
    "Yes, I agree.",
    "No, I do not agree.",
    "May I go to the board?",
    "Thank you, teacher.",
    "I need some help.",
]

BUILTIN = {
    "title": "How plants make food",
    "text": (
        "Plants make their own food. This process is called photosynthesis. "
        "Leaves contain chlorophyll, a green pigment that traps sunlight. "
        "Roots absorb water and minerals from the soil. "
        "Leaves take in carbon dioxide from the air through tiny pores called stomata. "
        "Using sunlight, the plant turns water and carbon dioxide into glucose and oxygen."
    ),
    "questions": [
        {"text": "What do plants need to make their own food?", "expected": "Plants need sunlight, water and carbon dioxide."},
        {"text": "Which part of the plant absorbs water from the soil?", "expected": "The roots absorb water from the soil."},
        {"text": "Name the green pigment found in leaves.", "expected": "The green pigment is chlorophyll."},
        {"text": "What gas do plants release during photosynthesis?", "expected": "Plants release oxygen."},
    ],
}


def extract_sentences(text: str, limit: int = 30) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", text.strip()))
    out = []
    for p in parts:
        n = len(p.split())
        if 3 <= n <= 22 and p not in out:
            out.append(p)
    return out[:limit]


def llm_generate(text: str, key: str, model: str, n_sentences: int = 20, n_questions: int = 5) -> dict | None:
    """Ask a language model for practice sentences + questions. Returns None on any failure."""
    prompt = (
        "You help a teacher prepare a lesson for a student who records short spoken sentences to "
        "personalise a speech recogniser. From the chapter below, write:\n"
        f"1. up to {n_sentences} short, clear practice sentences (4-14 words) that use the chapter's "
        "key subject words, each different in sound and structure;\n"
        f"2. {n_questions} short questions answerable in one sentence, each with the expected answer.\n"
        "Use only facts stated in the chapter. Reply with JSON only: "
        '{"sentences": ["..."], "questions": [{"text": "...", "expected": "..."}]}\n\nChapter:\n' + text[:6000]
    )
    try:
        r = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            json={"model": model, "max_tokens": 1500, "messages": [{"role": "user", "content": prompt}]},
            timeout=40)
        r.raise_for_status()
        raw = "".join(b.get("text", "") for b in r.json().get("content", []))
        data = json.loads(raw[raw.index("{"): raw.rindex("}") + 1])
        sents = [s.strip() for s in data.get("sentences", []) if isinstance(s, str) and 2 < len(s.split()) <= 25]
        qs = [{"text": q["text"].strip(), "expected": q.get("expected", "").strip()}
              for q in data.get("questions", []) if isinstance(q, dict) and q.get("text")]
        return {"sentences": sents[:n_sentences], "questions": qs[:n_questions]} if sents else None
    except Exception:
        return None


def build_lesson(title: str, text: str, questions: list[dict] | None, key: str, model: str) -> dict:
    gen = llm_generate(text, key, model) if key else None
    sentences = gen["sentences"] if gen else extract_sentences(text)
    qs = questions or (gen["questions"] if gen else [])
    return {"id": uuid.uuid4().hex[:8], "title": title.strip(), "text": text.strip(),
            "sentences": sentences, "questions": qs, "generated_by": "language model" if gen else "rule-based"}
