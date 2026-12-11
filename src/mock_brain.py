"""
Mock brain: a simple rule-based "fake AI" (roadmap step 5, mock mode)

It understands a customer message with keyword lists in English,
Egyptian Arabic and Franco. No API key and no internet needed.

The main function is analyze(text, received_at). It returns a dictionary:
    {
        "intent":   "sales_inquiry" | "test_drive" | "service_booking" | "complaint" | "other",
        "language": "en" | "ar" | "franco" | "mixed",
        "brand":    "Mercedes" | "Jeep" | ... or None,
        "models":   ["GLC", ...]  (can be empty),
        "date":     "2026-12-12" or None,
        "time":     "14:00" or None,
        "period":   "morning" | "afternoon" | None,
        "name":     "Karim" or None,
        "phone":    "01000000102" or None,
    }

In roadmap step 7 a Claude brain will return the SAME dictionary,
so the rest of the agent does not need to change.

Limits (honest): keyword rules only catch words we thought of.
They were written while looking at the 30 sample messages, so they will
score better on those messages than on new, unseen ones.
"""

import re
from datetime import date, datetime, timedelta

# ============================================================
# 1. Cleaning the text
# ============================================================

ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

# Different spellings of the same Arabic letter -> one spelling
ARABIC_LETTERS = str.maketrans({
    "أ": "ا", "إ": "ا", "آ": "ا",
    "ة": "ه",
    "ى": "ي",
    "ـ": "",   # tatweel (decorative stretch, like in "للـ")
})

ARABIC_LETTER = "\u0621-\u064A"  # range of Arabic letters (without Arabic digits)


def convert_digits(text):
    """'٠١٠' -> '010'"""
    return text.translate(ARABIC_DIGITS)


def normalize(text):
    """Text used for keyword matching: digits 0-9, small letters, one Arabic spelling."""
    return convert_digits(text).lower().translate(ARABIC_LETTERS)


def find_keyword(text, keyword):
    """Position of the keyword in the (normalized) text, or -1 if not found.
    Latin words must be whole words: 'offer' should not match inside 'offering'."""
    keyword = normalize(keyword)
    if re.search("[a-z]", keyword):
        match = re.search(r"(?<![a-z0-9])" + re.escape(keyword) + r"(?![a-z0-9])", text)
        return match.start() if match else -1
    return text.find(keyword)  # Arabic: simple search


def find_word(text, word):
    """Like find_keyword, but an Arabic word must also be a whole word.
    It may start with a small prefix like و / ب / ل / ال  ('والسبت', 'المرسيدس').
    This stops 'جيب' (Jeep) from matching inside 'يجيب' (he brings)."""
    word = normalize(word)
    if re.search("[a-z]", word):
        return find_keyword(text, word)
    pattern = (rf"(?<![{ARABIC_LETTER}])(?:و|ب|ل|لل|ال|وال|بال)?"
               + re.escape(word) + rf"(?![{ARABIC_LETTER}])")
    match = re.search(pattern, text)
    return match.start() if match else -1


def first_position(text, keywords, whole_words=False):
    """Smallest position of any keyword in the list, or -1."""
    search = find_word if whole_words else find_keyword
    positions = [p for p in (search(text, k) for k in keywords) if p >= 0]
    return min(positions) if positions else -1


# ============================================================
# 2. Intent (FR-02)
# ============================================================

COMPLAINT_WORDS = [
    # English
    "complain", "complaint", "disappointed", "wasted", "charged twice",
    "unacceptable", "terrible", "worst", "angry", "never received",
    # Arabic
    "شكوى", "محدش بيرد", "محدش رد", "وحشة", "مستلمتهاش", "تالت مرة",
    "أسوأ", "زعلان", "مش مقبول",
    # Franco
    "shakwa", "ma7adesh byrod", "wa7sh", "wa7sha",
]

TEST_DRIVE_WORDS = [
    "test drive", "test-drive", "testdrive",
    "تجربة قيادة", "أجرب", "اجربها",
    "agarab", "agarrab",
]

SERVICE_WORDS = [
    "service", "maintenance", "oil change", "brake", "brakes", "tyres", "tires",
    "صيانة", "كاوتش", "فرامل", "تغيير زيت",
    "siana", "seyana", "farameel", "frameel",
]

SALES_WORDS = [
    "price", "prices", "how much", "cost", "installment", "offer", "offers",
    "available", "do you have", "difference", "discount",
    "سعر", "أسعار", "تقسيط", "عرض", "عروض", "الفرق", "عندكم", "متاح", "خصم",
    "as3ar", "se3r", "s3r", "ta2seet", "3ard", "3orood", "3andoko", "3andko",
]


def classify_intent(text):
    """FR-02: decide what the customer wants.
    1) Any complaint word -> complaint (complaints are high priority, FR-06).
    2) Otherwise the intent whose keyword appears FIRST in the message wins.
    3) No keyword found -> 'other' (greeting, spam, job question, ...)."""
    clean = normalize(text)

    if first_position(clean, COMPLAINT_WORDS) >= 0:
        return "complaint"

    found = {}
    for intent, words in [("test_drive", TEST_DRIVE_WORDS),
                          ("service_booking", SERVICE_WORDS),
                          ("sales_inquiry", SALES_WORDS)]:
        position = first_position(clean, words)
        if position >= 0:
            found[intent] = position

    if not found:
        return "other"
    return min(found, key=found.get)  # the intent mentioned first


# ============================================================
# 3. Language (for the reply, FR-05)
# ============================================================

FRANCO_PATTERN = r"[a-z][2375][a-z]|\b[2375][a-z]|[a-z][2375]\b"   # a3mel, 3ayez, sob7


def detect_language(text):
    arabic = len(re.findall(f"[{ARABIC_LETTER}]", text))
    latin = len(re.findall("[A-Za-z]", text))
    if arabic + latin == 0:
        return "en"
    arabic_share = arabic / (arabic + latin)
    if arabic_share > 0.8:
        return "ar"
    if arabic_share > 0.2:
        return "mixed"
    if re.search(FRANCO_PATTERN, text.lower()):
        return "franco"
    return "en"


# ============================================================
# 4. Car brand and model (FR-03)
# ============================================================

# (brand, model, words that mean this model)
MODELS = [
    ("Mercedes", "C-Class", ["c-class", "c class", "c180", "c200", "c300", "سي كلاس"]),
    ("Mercedes", "E-Class", ["e-class", "e class", "e200", "e300"]),
    ("Mercedes", "GLC", ["glc"]),
    ("Mercedes", "GLA", ["gla"]),
    ("Jeep", "Compass", ["compass", "كومباس", "كومبس"]),
    ("Jeep", "Grand Cherokee", ["grand cherokee", "cherokee", "جراند شيروكي", "شيروكي"]),
    ("Jeep", "Wrangler", ["wrangler", "رانجلر"]),
    ("Alfa Romeo", "Giulia", ["giulia", "جوليا"]),
    ("Alfa Romeo", "Stelvio", ["stelvio", "ستيلفيو"]),
    ("Alfa Romeo", "Tonale", ["tonale", "تونالي"]),
]

BRANDS = [
    ("Mercedes", ["mercedes", "benz", "مرسيدس"]),
    ("Jeep", ["jeep", "جيب"]),
    ("Alfa Romeo", ["alfa romeo", "alfa", "الفا روميو"]),
    ("Lynk & Co", ["lynk", "لينك"]),
]

# Lynk & Co models are numbers: "Lynk & Co 01", "لينك اند كو 05"
LYNK_PATTERN = r"(?:lynk\s*(?:&|and)?\s*co|لينك\s*(?:اند|and|&)?\s*كو)\s*(0[1-9])"


def extract_car(text):
    """Returns (brand, [models]) in the order the customer wrote them."""
    clean = normalize(text)
    found = []  # (position, brand, model)

    for brand, model, words in MODELS:
        position = first_position(clean, words, whole_words=True)
        if position >= 0:
            found.append((position, brand, model))

    for match in re.finditer(LYNK_PATTERN, clean):
        found.append((match.start(), "Lynk & Co", match.group(1)))

    found.sort()
    models = []
    for _, _, model in found:
        if model not in models:
            models.append(model)

    if found:
        return found[0][1], models  # brand of the first model

    # No model, maybe only the brand: "my Jeep is ready"
    brand_positions = [(first_position(clean, words, whole_words=True), brand)
                       for brand, words in BRANDS]
    brand_positions = [(p, b) for p, b in brand_positions if p >= 0]
    if brand_positions:
        return min(brand_positions)[1], []
    return None, []


# ============================================================
# 5. Date and time (FR-03)
# ============================================================

WEEKDAYS = {   # Python: Monday = 0 ... Sunday = 6
    0: ["monday", "el itnein", "el etnein", "الاتنين", "الإثنين"],
    1: ["tuesday", "el talat", "التلات", "الثلاثاء"],
    2: ["wednesday", "el arba3", "الأربع", "الأربعاء"],
    3: ["thursday", "el khamis", "الخميس"],
    4: ["friday", "el gom3a", "الجمعة"],
    5: ["saturday", "el sabt", "السبت"],
    6: ["sunday", "el 7ad", "el had", "الحد", "الأحد"],
}
TOMORROW_WORDS = ["tomorrow", "bokra", "بكرة"]
TODAY_WORDS = ["today", "enharda", "النهارده"]

MORNING_WORDS = ["morning", "el sob7", "sob7", "الصبح", "صباحا"]
AFTERNOON_WORDS = ["afternoon", "ba3d el dohr", "ba3d el zohr", "بعد الضهر", "بعد الظهر"]

# "at 12", "el sa3a 4", "الساعة ٢ الضهر"
TIME_PATTERN = (r"(?:(?<![a-z])at|sa3a|الساعه)\s*(\d{1,2})(?::(\d{2}))?(?![\d,])"
                r"\s*(am|pm|الضهر|الظهر|الصبح|بالليل)?")


def extract_date(text, received):
    """Turn 'bokra' / 'Saturday' / 'يوم الحد' into a real date.
    Dates are counted from the day the message was received."""
    clean = normalize(text)
    if first_position(clean, TOMORROW_WORDS, whole_words=True) >= 0:
        return received + timedelta(days=1)
    if first_position(clean, TODAY_WORDS, whole_words=True) >= 0:
        return received

    found = []
    for weekday, words in WEEKDAYS.items():
        position = first_position(clean, words, whole_words=True)
        if position >= 0:
            found.append((position, weekday))
    if not found:
        return None
    weekday = min(found)[1]
    days_ahead = (weekday - received.weekday()) % 7 or 7  # next one, never today
    return received + timedelta(days=days_ahead)


def extract_time(text):
    """Returns (time, period): ('16:00', None) or (None, 'morning') or (None, None)."""
    clean = normalize(text)
    match = re.search(TIME_PATTERN, clean)
    if match:
        hour = int(match.group(1))
        minute = match.group(2) or "00"
        suffix = match.group(3)
        if suffix in ("pm", "الضهر", "الظهر", "بالليل") and hour < 12:
            hour += 12
        elif suffix is None and 1 <= hour <= 7:
            hour += 12  # the showroom is open in the day: "4" means 4 pm
        if 0 <= hour <= 23:
            return f"{hour:02d}:{minute}", None

    if first_position(clean, MORNING_WORDS) >= 0:
        return None, "morning"
    if first_position(clean, AFTERNOON_WORDS) >= 0:
        return None, "afternoon"
    return None, None


# ============================================================
# 6. Name and phone (FR-03)
# ============================================================

# Egyptian mobile: 01xxxxxxxxx, or +201xxxxxxxxx (with country code the first 0 is dropped)
PHONE_PATTERN = r"(?<!\d)(?:\+?20|0)(1[0125]\d{8})(?!\d)"

NAME_PATTERNS = [
    r"(?i:\bname\s*(?:is|:)\s*)([A-Z][a-z]+(?: [A-Z][a-z]+)?)",          # Name: Mona Adel
    r"\bana\s+([A-Z][a-z]+)",                                             # ana Karim
    rf"(?:اسمي|معاكم)\s+([{ARABIC_LETTER}]+"
    rf"(?:\s+[{ARABIC_LETTER}]+(?=\s*(?:\d|$|[،,.!?])))?)",              # اسمي سارة / معاكم أحمد سمير
    r"([A-Z][a-z]+ [A-Z][a-z]+)[\s,-]*(?:\+?20|0)1[0125]\d{8}",          # Hany Mourad 0100...
]


def extract_phone(text):
    match = re.search(PHONE_PATTERN, convert_digits(text))
    return "0" + match.group(1) if match else None   # always save as 01xxxxxxxxx


def extract_name(text):
    text = convert_digits(text)  # keep the original letters (أحمد stays أحمد)
    for pattern in NAME_PATTERNS:
        match = re.search(pattern, text)
        if match:
            return match.group(1).strip()
    return None


# ============================================================
# 7. Everything together
# ============================================================

def analyze(text, received_at):
    """Understand one customer message.
    received_at: 'YYYY-MM-DD HH:MM' (used to turn 'bokra' into a date)."""
    received = datetime.strptime(received_at[:10], "%Y-%m-%d").date()
    brand, models = extract_car(text)
    found_date = extract_date(text, received)
    found_time, period = extract_time(text)
    return {
        "intent": classify_intent(text),
        "language": detect_language(text),
        "brand": brand,
        "models": models,
        "date": found_date.isoformat() if found_date else None,
        "time": found_time,
        "period": period,
        "name": extract_name(text),
        "phone": extract_phone(text),
    }
