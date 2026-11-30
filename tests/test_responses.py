import unittest

from app.responses import response_for


class ResponseTests(unittest.TestCase):
    def test_known_russian_response(self):
        self.assertIn("погод", response_for("weather_query", "ru").lower())

    def test_unknown_response_contains_label(self):
        self.assertIn("iot hue lighton", response_for("iot_hue_lighton", "en"))

    def test_low_confidence_fallback(self):
        self.assertIn("не уверен", response_for("alarm_set", "ru", confident=False).lower())


if __name__ == "__main__":
    unittest.main()
