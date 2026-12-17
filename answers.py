"""The answers the bot gives without asking the AI, in three languages.

Why they exist: the free AI plan allows about 100 questions a day. The questions
most visitors ask are answered from here: instantly, always the same, and even
when the AI service is down.

To change a fact, change it in ANSWERS below (all three languages) and in INFO
in app.py, then run `pnpm test`.
"""
import re

LANGUAGES = {"en": "English", "am": "አማርኛ", "om": "Afaan Oromoo"}

ANSWERS = {
    "greeting": {
        "en": "Hello, and welcome. What would you like to know about the school?",
        "am": "ሰላም፣ እንኳን ደህና መጡ። ስለ ትምህርት ቤቱ ምን ማወቅ ይፈልጋሉ?",
        "om": "Akkam, baga nagaan dhufte. Waa'ee mana barumsichaa maal beekuu barbaadda?",
    },
    "location": {
        "en": "ASTU Special School is in Adama, Ethiopia. It is a secondary school under "
              "Adama Science and Technology University (ASTU).",
        "am": "ASTU ልዩ ትምህርት ቤት የሚገኘው በአዳማ፣ ኢትዮጵያ ነው። በአዳማ ሳይንስና ቴክኖሎጂ ዩኒቨርሲቲ (ASTU) "
              "ሥር ያለ ሁለተኛ ደረጃ ትምህርት ቤት ነው።",
        "om": "Manni Barumsaa Addaa ASTU magaalaa Adaamaa, Itoophiyaa keessatti argama. Mana barumsaa "
              "sadarkaa lammaffaa Yunivarsiitii Saayinsii fi Teeknooloojii Adaamaa (ASTU) jala jiruudha.",
    },
    "leaders": {
        "en": "The director is **Mr. Garedew Jima**. The vice director is **Mr. Mekonen Kebede**.",
        "am": "የትምህርት ቤቱ ዳይሬክተር **Mr. Garedew Jima** ናቸው። ምክትል ዳይሬክተሩ **Mr. Mekonen Kebede** ናቸው።",
        "om": "Daayirektarri mana barumsichaa **Mr. Garedew Jima** dha. Itti aanaan daayirektaraa immoo "
              "**Mr. Mekonen Kebede** dha.",
    },
    "contact": {
        "en": "You can reach the school here:\n- Phone: 022 211 8846\n- Email: astuss@gmail.com\n"
              "- Telegram: @ASTU_SPS",
        "am": "ትምህርት ቤቱን በእነዚህ ማግኘት ይችላሉ፦\n- ስልክ፦ 022 211 8846\n- ኢሜይል፦ astuss@gmail.com\n"
              "- ቴሌግራም፦ @ASTU_SPS",
        "om": "Mana barumsichaa karaa kanaan qunnamuu dandeessa:\n- Bilbila: 022 211 8846\n"
              "- Imeelii: astuss@gmail.com\n- Telegiraama: @ASTU_SPS",
    },
    "focus": {
        "en": "The school focuses on academic excellence. It promotes science and technology education, "
              "critical thinking, problem solving, collaboration, discipline and healthy academic competition.",
        "am": "ትምህርት ቤቱ በትምህርት የላቀ ውጤት ላይ ያተኩራል። የሳይንስና ቴክኖሎጂ ትምህርትን፣ በጥልቀት ማሰብን፣ ችግር መፍታትን፣ "
              "ትብብርን፣ ሥነ ሥርዓትንና ጤናማ የትምህርት ውድድርን ያበረታታል።",
        "om": "Manni barumsichaa bu'aa barnootaa olaanaa irratti xiyyeeffata. Barnoota saayinsii fi "
              "teeknooloojii, gadi fageenyaan yaaduu, rakkoo furuu, waliin hojjechuu, naamusaa fi "
              "dorgommii barnootaa fayya qabeessa ni jajjabeessa.",
    },
    "boarding": {
        "en": "No. ASTU Special School is a non-boarding secondary school.",
        "am": "አይ፣ ASTU ልዩ ትምህርት ቤት አዳሪ ትምህርት ቤት አይደለም።",
        "om": "Lakki. Barattoonni mana barumsichaa keessa hin bulan.",
    },
    "complaint": {
        "en": "Choose **Submit a complaint** on this page. You don't have to give your name. "
              "You will get a private code. Keep it, and enter it under **Check a reply** to read the school's answer.",
        "am": "በዚህ ገጽ ላይ **Submit a complaint** የሚለውን ይጫኑ። ስምዎን መጻፍ ግዴታ አይደለም። ሲልኩ የግል ኮድ ይሰጥዎታል። "
              "የትምህርት ቤቱን መልስ ለማየት ኮዱን **Check a reply** ውስጥ ያስገቡ።",
        "om": "Fuula kana irratti **Submit a complaint** kan jedhu tuqi. Maqaa kee barreessuun dirqama miti. "
              "Yeroo ergitu koodii dhuunfaa ni argatta. Deebii mana barumsichaa ilaaluuf koodii sana "
              "**Check a reply** keessa galchi.",
    },
    "unknown": {
        "en": "I don't have that information yet. Please ask the school directly on 022 211 8846, "
              "or on Telegram at @ASTU_SPS.",
        "am": "ይህ መረጃ እስካሁን የለኝም። እባክዎ ትምህርት ቤቱን በስልክ 022 211 8846 ወይም በቴሌግራም @ASTU_SPS ይጠይቁ።",
        "om": "Odeeffannoo kana ammaaf hin qabu. Maaloo mana barumsichaa bilbila 022 211 8846 ykn "
              "Telegiraama @ASTU_SPS irratti gaafadhu.",
    },
}

# What the home page shows in each language. The four questions are always
# answered from ANSWERS, so they work even without the AI.
HOME = {
    "en": {
        "headline": ("Ask anything about our", "school", "."),
        "placeholder": "Type your question",
        "button": "Ask",
        "questions": [
            ("location", "Where is the school?"),
            ("leaders", "Who is the director?"),
            ("contact", "How do I contact the school?"),
            ("focus", "What does the school focus on?"),
        ],
    },
    "am": {
        "headline": ("ስለ", "ትምህርት ቤታችን", " ማንኛውንም ነገር ይጠይቁ።"),
        "placeholder": "ጥያቄዎን ይጻፉ",
        "button": "ጠይቅ",
        "questions": [
            ("location", "ትምህርት ቤቱ የት ነው?"),
            ("leaders", "ዳይሬክተሩ ማን ናቸው?"),
            ("contact", "ትምህርት ቤቱን እንዴት ማግኘት እችላለሁ?"),
            ("focus", "ትምህርት ቤቱ በምን ላይ ያተኩራል?"),
        ],
    },
    "om": {
        "headline": ("Waa'ee", "mana barumsaa keenyaa", " waan barbaaddan gaafadhaa."),
        "placeholder": "Gaaffii kee barreessi",
        "button": "Gaafadhu",
        "questions": [
            ("location", "Manni barumsichaa eessa jira?"),
            ("leaders", "Daayirektarri eenyu?"),
            ("contact", "Mana barumsichaa akkamittin qunnama?"),
            ("focus", "Manni barumsichaa maal irratti xiyyeeffata?"),
        ],
    },
}

_SCHOOL = r"(?:the |this |your |our )?(?:astu special school|special school|astu|school|campus)"

# A question must match one of these from start to end. Anything longer or
# different goes to the AI, so "Where is the director from?" is not answered
# with the school's address.
_EXACT = {
    "greeting": r"(?:hi|hello|hey|hi there|hello there|good (?:morning|afternoon|evening)|selam|salam|ሰላም|ሰላም ነው|"
                r"ጤና ይስጥልኝ|akkam|akkam jirta|akkam jirtu|nagaa)",
    "location": rf"(?:where(?: is|s)? {_SCHOOL}(?: located| found)?|where (?:does|do) {_SCHOOL} locate[ds]?|"
                rf"(?:what is |whats )?(?:the )?(?:location|address)(?: of {_SCHOOL})?|{_SCHOOL} (?:location|address)|"
                r"(?:ትምህርት ቤቱ|ት ቤቱ) (?:የት ነው|የት ይገኛል|የት ነው የሚገኘው)|"
                r"(?:manni barumsaa|manni barumsichaa|manni barumsaa kun) eessa(?:tti)? (?:jira|argama))",
    "leaders": rf"(?:who(?: is| are|s)? (?:the |your )?(?:current )?(?:vice )?(?:director|principal|head)s?"
               rf"(?: and (?:the )?vice director)?(?: (?:of|at) {_SCHOOL})?|"
               r"(?:የትምህርት ቤቱ |የት ቤቱ )?(?:ምክትል )?ዳይሬክተር(?:ሩ|ቱ)? ማን (?:ነው|ናቸው|ናት)|ዳይሬክተሩ ማን (?:ነው|ናቸው)|"
               r"(?:itti aanaan )?daa?yirektar(?:ri|ii|a|aan)?(?: mana barumsichaa| mana barumsaa)? eenyu(?: dha|dha)?)",
    "contact": rf"(?:how (?:can|do) (?:i|we) (?:contact|reach|call) {_SCHOOL}|contact(?: {_SCHOOL}| info| information)?|"
               rf"(?:what is |whats )?(?:the )?(?:{_SCHOOL} |schools )?(?:phone|telephone|contact)(?: number)?(?: of {_SCHOOL})?|"
               r"(?:የትምህርት ቤቱ )?ስልክ(?: ቁጥር)?(?: ስንት ነው)?|ትምህርት ቤቱን እንዴት ማግኘት (?:እችላለሁ|ይቻላል)|"
               r"mana barumsichaa akkamittin qunnama|lakkoofsi bilbilaa(?: mana barumsichaa)? meeqa)",
    "focus": rf"(?:what does {_SCHOOL} (?:focus on|promote|do)|what is {_SCHOOL}s? (?:focus|about)|"
             r"ትምህርት ቤቱ በምን ላይ ያተኩራል|manni barumsichaa maal irratti xiyyeeffata)",
    "boarding": rf"(?:is (?:it|{_SCHOOL}) (?:a )?boarding(?: school)?|(?:does|do) {_SCHOOL} have (?:a )?(?:dorm|dormitory|dorms|boarding)|"
                r"(?:ትምህርት ቤቱ )?አዳሪ (?:ትምህርት ቤት )?ነው)",
    "complaint": r"(?:how (?:can|do) i (?:submit|send|make|file|report) (?:a |my )?(?:complaint|suggestion|complaint or suggestion|feedback)"
                 rf"(?: to {_SCHOOL})?|how (?:can|do) i complain|(?:i want to|i would like to) complain|"
                 r"ቅሬታ እንዴት (?:ማቅረብ|መላክ) እችላለሁ|komii akkamittin (?:dhiyeessa|erga))",
}
_EXACT = {topic: re.compile(pattern) for topic, pattern in _EXACT.items()}

# Looser, whole-word matching. Used only when the AI cannot be reached.
_LOOSE = [
    ("complaint", r"complain\w*|complaint\w*|feedback|suggestion\w*|ticket|ቅሬታ\w*|komii\w*"),
    ("boarding", r"boarding|dorm\w*|hostel|አዳሪ"),
    ("leaders", r"director\w*|principal|headmaster|garedew|mekonen|ዳይሬክተ\w*|daa?yirekt\w*"),
    ("contact", r"contact\w*|phone|telephone|email|telegram|call|reach|ስልክ\w*|ኢሜይል|ቴሌግራም|bilbil\w*|qunnam\w*|imeelii"),
    ("location", r"where|located|location|address|የት|አድራሻ\w*|eessa\w*"),
    ("focus", r"focus\w*|promot\w*|mission|values?|about|ያተኩራል|xiyyeeff\w*"),
]
_LOOSE = [(topic, re.compile(rf"\b(?:{words})\b")) for topic, words in _LOOSE]

_OROMO_WORDS = re.compile(
    r"\b(?:eessa\w*|eenyu\w*|maal\w*|akkam\w*|meeqa|yoom|maaliif|mana|manni|barumsa\w*|barumsicha\w*|barat\w*|"
    r"baraa\w*|daayirekt\w*|jira|argama|waa'ee|waaee|nagaa\w*|galatoomi|bilbil\w*|qunnam\w*|komii\w*|"
    r"danda\w*|barbaad\w*|kana|kun|irratti|keessa\w*|afaan|oromoo?)\b")


def detect_language(text):
    if re.search(r"[ሀ-፿]", text):
        return "am"
    return "om" if _OROMO_WORDS.search(text.lower()) else "en"


def _simplify(text):
    text = re.sub(r"['’`]s\b", "s", text.lower())
    text = re.sub(r"\b(?:please|hello|hi) (?=\w+ \w+)", "", text)
    return " ".join(re.sub(r"[^\w]+", " ", text).split())


def saved_answer(question):
    """The stored answer, or None when the question should go to the AI."""
    text = _simplify(question)
    for topic, pattern in _EXACT.items():
        if pattern.fullmatch(text):
            return ANSWERS[topic][detect_language(question)]
    return None


def backup_answer(question):
    """Best answer available when the AI cannot be reached."""
    exact = saved_answer(question)
    if exact:
        return exact
    text = _simplify(question)
    for topic, pattern in _LOOSE:
        if pattern.search(text):
            return ANSWERS[topic][detect_language(question)]
    return ANSWERS["unknown"][detect_language(question)]


def language_guide(question):
    """Checked sentences in the visitor's language, so the AI copies good wording."""
    language = detect_language(question)
    if language == "en":
        return ""
    facts = "\n".join(f"- {ANSWERS[topic][language]}" for topic in
                      ("location", "leaders", "contact", "focus", "boarding", "complaint", "unknown"))
    return (f"The visitor writes in {'Amharic' if language == 'am' else 'Afaan Oromo'}. Answer in that language. "
            "Reuse these checked sentences word for word whenever they answer the question, "
            f"and keep people's names in Latin letters:\n{facts}")
