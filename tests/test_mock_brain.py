"""
Automatic checks for src/mock_brain.py (roadmap step 5a)

Run from the project folder (with .venv active):
    python -m unittest discover tests -v

Most examples here are NEW sentences (not from data/messages.csv),
to check that the rules work in general, not only on our sample data.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from mock_brain import (analyze, classify_intent, detect_language,  # noqa: E402
                        extract_car, extract_name, extract_phone, extract_time)

RECEIVED = "2026-12-11 10:00"   # a Friday


class IntentTests(unittest.TestCase):
    """FR-02: classify intent"""

    def check(self, text, expected):
        self.assertEqual(classify_intent(text), expected, msg=text)

    def test_sales_inquiry(self):
        self.check("What is the price of the Jeep Compass?", "sales_inquiry")
        self.check("عايز اعرف سعر المرسيدس", "sales_inquiry")
        self.check("fe ta2seet 3ala el Tonale?", "sales_inquiry")

    def test_test_drive(self):
        self.check("I would like a test drive in the GLC", "test_drive")
        self.check("ينفع أجرب الجيب رانجلر؟", "test_drive")

    def test_service_booking(self):
        self.check("Please book an oil change for my Stelvio", "service_booking")
        self.check("عايز أعمل صيانة للعربية", "service_booking")

    def test_complaint_wins_over_other_words(self):
        """Mentions 'service' and 'price' but is a complaint -> complaint (FR-06)."""
        self.check("Terrible experience, the service price was wrong", "complaint")
        self.check("محدش بيرد على التليفون خالص", "complaint")

    def test_first_mentioned_intent_wins(self):
        self.check("Book a service for my Compass, and maybe a test drive later", "service_booking")
        self.check("Test drive first please, then the price", "test_drive")

    def test_unknown_is_other(self):
        self.check("Good morning!", "other")
        self.check("Where is your branch?", "other")


class LanguageTests(unittest.TestCase):

    def test_languages(self):
        self.assertEqual(detect_language("When can I visit you?"), "en")
        self.assertEqual(detect_language("عايز أعرف العنوان"), "ar")
        self.assertEqual(detect_language("3ayez a3rf el 3enwan"), "franco")
        self.assertEqual(detect_language("عايز أعرف معاد الـ service بتاع الـ Jeep"), "mixed")

    def test_car_name_with_digits_is_not_franco(self):
        self.assertEqual(detect_language("Is the C200 available?"), "en")


class CarTests(unittest.TestCase):
    """FR-03: extract car brand and model"""

    def test_model_gives_brand(self):
        self.assertEqual(extract_car("I like the Giulia"), ("Alfa Romeo", ["Giulia"]))

    def test_arabic_model(self):
        self.assertEqual(extract_car("بكام الكومباس؟"), ("Jeep", ["Compass"]))

    def test_lynk_number_models(self):
        self.assertEqual(extract_car("لينك اند كو 01 متاحة؟"), ("Lynk & Co", ["01"]))
        self.assertEqual(extract_car("Lynk&Co 05 price"), ("Lynk & Co", ["05"]))

    def test_two_models_in_order(self):
        self.assertEqual(extract_car("Wrangler or Compass?"), ("Jeep", ["Wrangler", "Compass"]))

    def test_brand_only(self):
        self.assertEqual(extract_car("My Mercedes makes a noise"), ("Mercedes", []))

    def test_jeep_inside_another_arabic_word_is_ignored(self):
        """'يجيب' means 'he brings', it is not the brand Jeep."""
        self.assertEqual(extract_car("ممكن حد يجيب العربية؟"), (None, []))


class DateTimeTests(unittest.TestCase):
    """FR-03: preferred date/time. Received on Friday 2026-12-11."""

    def date_of(self, text):
        return analyze(text, RECEIVED)["date"]

    def test_tomorrow(self):
        self.assertEqual(self.date_of("ينفع بكرة؟"), "2026-12-12")
        self.assertEqual(self.date_of("bokra el sob7"), "2026-12-12")

    def test_weekdays(self):
        self.assertEqual(self.date_of("next Tuesday please"), "2026-12-15")
        self.assertEqual(self.date_of("يوم الخميس"), "2026-12-17")
        self.assertEqual(self.date_of("yom el 7ad"), "2026-12-13")

    def test_same_weekday_means_next_week(self):
        """Received on a Friday: 'Friday' means next Friday, not today."""
        self.assertEqual(self.date_of("Friday"), "2026-12-18")

    def test_no_date(self):
        self.assertIsNone(self.date_of("How much is the GLC?"))

    def test_times(self):
        self.assertEqual(extract_time("at 11"), ("11:00", None))
        self.assertEqual(extract_time("at 3:30 pm"), ("15:30", None))
        self.assertEqual(extract_time("el sa3a 5"), ("17:00", None))   # 5 -> 5 pm
        self.assertEqual(extract_time("الساعة ١٠ الصبح"), ("10:00", None))
        self.assertEqual(extract_time("Sunday morning"), (None, "morning"))
        self.assertEqual(extract_time("بعد الضهر"), (None, "afternoon"))

    def test_numbers_that_are_not_times(self):
        self.assertEqual(extract_time("my car has 20,000 km"), (None, None))


class ContactTests(unittest.TestCase):
    """FR-03: name and phone"""

    def test_phone_in_arabic_digits(self):
        self.assertEqual(extract_phone("رقمي ٠١٢٣٤٥٦٧٨٩٠"), "01234567890")

    def test_phone_with_country_code(self):
        self.assertEqual(extract_phone("call +201112223334"), "01112223334")

    def test_names(self):
        self.assertEqual(extract_name("My name is Laila Nabil"), "Laila Nabil")
        self.assertEqual(extract_name("ana Mostafa, 3ayez a3rf"), "Mostafa")
        self.assertEqual(extract_name("اسمي منى 01000000999"), "منى")
        self.assertEqual(extract_name("Tarek Saleh 01000000999"), "Tarek Saleh")

    def test_ana_with_small_letter_is_not_a_name(self):
        """'ana 3ayez' = 'I want', not a name."""
        self.assertIsNone(extract_name("ana 3ayez a7gez"))


if __name__ == "__main__":
    unittest.main()
