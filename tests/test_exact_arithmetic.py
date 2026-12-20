"""Regression coverage for deterministic calculator requests."""
import unittest

from app.utils.math_answer import exact_arithmetic


class ExactArithmeticTests(unittest.TestCase):
    def test_exact_arithmetic(self):
        for question, result in [
            ("calculate 2 + 3 * 4", "14"),
            ("1/3 + 1/6", "1/2"),
            ("0.1 + 0.2", "3/10"),
            ("(2+3)^2", "25"),
            ("-3 × 4", "-12"),
            ("7÷2", "7/2"),
        ]:
            with self.subTest(question=question):
                self.assertIn("Final answer: " + result + "**", exact_arithmetic(question))

    def test_reject_unsafe_or_ambiguous(self):
        for question in ["1/0", "2^1000", "x+2=4", "1 // 2", "2**2**20", "open('test')", "12", "(-2)^0.5"]:
            with self.subTest(question=question):
                self.assertIsNone(exact_arithmetic(question))
