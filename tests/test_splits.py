import csv
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "training"))
from common import normalise, load_plan, select, split_summary

class SplitTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.manifest = self.root / "manifest.csv"
        self.rows = [dict(utterance_id=f"F01_Session1_{i:04}", speaker="F01", session="Session1",
                          audio=f"{i}.wav", text=f"word {i//2}!" if i % 2 else f"WORD {i//2}",
                          duration=1.5, sample_rate=16000, microphone="wav_headMic") for i in range(120)]
        self.write(self.rows)
    def write(self, rows):
        with self.manifest.open("w", newline="", encoding="utf8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    def test_split(self):
        p = self.root / "split.json"
        plan, lookup = load_plan(self.manifest, "F01", p)
        parts = [set(plan[k]) for k in ("train", "validation", "test")]
        groups = [{lookup[i]["prompt_key"] for i in part} for part in parts]
        for i in range(3):
            for j in range(i):
                self.assertFalse(parts[i] & parts[j])
                self.assertFalse(groups[i] & groups[j])
        self.assertEqual(len(set.union(*parts)), 120)
        self.assertEqual(select(plan, lookup, "train", 10), select(plan, lookup, "train", 25)[:10])
        with self.assertRaises(ValueError):
            select(plan, lookup, "train", 999)
        self.write(list(reversed(self.rows)))
        self.assertEqual(plan, load_plan(self.manifest, "F01", p)[0])
        self.assertEqual(sum(x["utterances"] for x in split_summary(plan, lookup).values()), 120)
        self.rows[0]["text"] = "changed"
        self.write(self.rows)
        with self.assertRaises(ValueError):
            load_plan(self.manifest, "F01", p)
    def test_duplicate(self):
        self.write(self.rows + [self.rows[0]])
        with self.assertRaises(ValueError):
            load_plan(self.manifest, "F01", self.root / "split.json")
    def test_normalise(self):
        self.assertEqual(normalise("  Don't, STOP! "), "dont stop")
        self.assertEqual(normalise("DON’T stop"), "dont stop")

if __name__ == "__main__":
    unittest.main()
