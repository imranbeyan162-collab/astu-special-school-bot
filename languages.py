"""Which of the three languages a text is written in."""
import re

LANGUAGES = {"en": "English", "am": "አማርኛ", "om": "Afaan Oromoo"}

_OROMO_WORDS = re.compile(
    r"\b(?:eessa\w*|eenyu\w*|maal\w*|akkam\w*|meeqa|yoom|maaliif|mana|manni|barumsa\w*|barumsicha\w*|barat\w*|"
    r"baraa\w*|daayirekt\w*|jira|argama|waa'ee|waaee|nagaa\w*|galatoomi|bilbil\w*|qunnam\w*|komii\w*|"
    r"danda\w*|barbaad\w*|kana|kun|irratti|keessa\w*|afaan|oromoo?)\b")


def detect_language(text):
    if re.search(r"[ሀ-፿]", text):
        return "am"
    return "om" if _OROMO_WORDS.search(text.lower()) else "en"
