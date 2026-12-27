import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "training"))
from finetune_whisper_lora import EarlyStopping

class EarlyStoppingTest(unittest.TestCase):
    def test_eight_consecutive_non_improvements(self):
        stop = EarlyStopping(8)
        self.assertEqual(stop.update(1.0), (True, False))
        for _ in range(7):
            self.assertEqual(stop.update(1.0), (False, False))
        self.assertEqual(stop.update(1.1), (False, True))
    def test_improvement_resets_patience(self):
        stop = EarlyStopping(8)
        stop.update(1.0)
        for _ in range(7):
            stop.update(1.1)
        self.assertEqual(stop.update(.9), (True, False))
        self.assertEqual(stop.bad_epochs, 0)
        self.assertEqual(stop.best, .9)
    def test_ten_patience(self):
        stop = EarlyStopping(10)
        stop.update(1.0)
        for _ in range(9):
            self.assertFalse(stop.update(1.0)[1])
        self.assertTrue(stop.update(1.0)[1])
    def test_nonfinite_rejected(self):
        with self.assertRaises(RuntimeError):
            EarlyStopping().update(float("nan"))
