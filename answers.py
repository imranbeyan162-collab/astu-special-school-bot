"""The answers the bot gives without asking the AI, in three languages.

Why they exist: the free AI plan allows about 100 questions a day. The questions
most visitors ask are answered from here: instantly, always the same, and even
when the AI service is down.

The names and contacts in {brackets} come from information.py, where the school can
change them on the admin website. To change another fact, change it in ANSWERS below
(all three languages) and in INFO in app.py, then run `pnpm test`.
"""
import re

from information import DEFAULT_FACTS, score, text_for
from languages import LANGUAGES, detect_language  # noqa: F401 (app.py takes LANGUAGES from here)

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
        "en": "The director is **{director}**. The vice director is **{vice_director}**.",
        "am": "የትምህርት ቤቱ ዳይሬክተር **{director}** ናቸው። ምክትል ዳይሬክተሩ **{vice_director}** ናቸው።",
        "om": "Daayirektarri mana barumsichaa **{director}** dha. Itti aanaan daayirektaraa immoo "
              "**{vice_director}** dha.",
    },
    "contact": {
        "en": "You can reach the school here:\n- Phone: {phone}\n- Email: {email}\n"
              "- Telegram: {telegram}",
        "am": "ትምህርት ቤቱን በእነዚህ ማግኘት ይችላሉ፦\n- ስልክ፦ {phone}\n- ኢሜይል፦ {email}\n"
              "- ቴሌግራም፦ {telegram}",
        "om": "Mana barumsichaa karaa kanaan qunnamuu dandeessa:\n- Bilbila: {phone}\n"
              "- Imeelii: {email}\n- Telegiraama: {telegram}",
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
    "fees": {
        "en": "There is no school fee: studying at ASTU Special School is free. "
              "The school bus is a separate service with its own payment.",
        "am": "የትምህርት ቤት ክፍያ የለም፤ በASTU ልዩ ትምህርት ቤት መማር ነፃ ነው። "
              "የትምህርት ቤቱ አውቶቡስ ግን የራሱ ክፍያ ያለው የተለየ አገልግሎት ነው።",
        "om": "Kaffaltiin mana barumsaa hin jiru; Manni Barumsaa Addaa ASTU bilisaan barsiisa. "
              "Awutoobisiin mana barumsaa garuu tajaajila addaa kaffaltii mataa isaa qabuudha.",
    },
    "unknown": {
        "en": "I don't have that information yet. Please ask the school directly on {phone}, "
              "or on Telegram at {telegram}.",
        "am": "ይህ መረጃ እስካሁን የለኝም። እባክዎ ትምህርት ቤቱን በስልክ {phone} ወይም በቴሌግራም {telegram} ይጠይቁ።",
        "om": "Odeeffannoo kana ammaaf hin qabu. Maaloo mana barumsichaa bilbila {phone} ykn "
              "Telegiraama {telegram} irratti gaafadhu.",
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
    "fees": rf"(?:how much (?:is|are) (?:the )?(?:school |tuition )?fees?(?: (?:of|at|for) {_SCHOOL})?|"
            rf"(?:is there|do (?:i|we) pay|does {_SCHOOL} have) (?:a |any )?(?:school |tuition )?fees?|is {_SCHOOL} free|"
            r"(?:የትምህርት ቤቱ |የትምህርት ቤት )?ክፍያ(?:ው)? (?:ስንት ነው|አለ)|kaffaltiin(?: mana barumsaa| mana barumsichaa)? meeqa)",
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
    ("fees", r"fees?|tuition|cost\w*|ክፍያ\w*|kaffaltii\w*"),
    ("leaders", r"director\w*|principal|headmaster|garedew|mekonen|ዳይሬክተ\w*|daa?yirekt\w*"),
    ("contact", r"contact\w*|phone|telephone|email|telegram|call|reach|ስልክ\w*|ኢሜይል|ቴሌግራም|bilbil\w*|qunnam\w*|imeelii"),
    ("location", r"where|located|location|address|የት|አድራሻ\w*|eessa\w*"),
    ("focus", r"focus\w*|promot\w*|mission|values?|about|ያተኩራል|xiyyeeff\w*"),
]
_LOOSE = [(topic, re.compile(rf"\b(?:{words})\b")) for topic, words in _LOOSE]

def _simplify(text):
    text = re.sub(r"['’`]s\b", "s", text.lower())
    text = re.sub(r"\b(?:please|hello|hi) (?=\w+ \w+)", "", text)
    return " ".join(re.sub(r"[^\w]+", " ", text).split())


def answer(topic, language, facts=DEFAULT_FACTS):
    return ANSWERS[topic][language].format(**facts)


def saved_answer(question, facts=DEFAULT_FACTS, notes=()):
    """The stored answer, or None when the question should go to the AI.

    When the school wrote a note on the same subject, the AI answers, because it knows both.
    """
    text = _simplify(question)
    for topic, pattern in _EXACT.items():
        if pattern.fullmatch(text):
            words = dict(_LOOSE).get(topic)
            if words and any(words.search(" ".join(note.get("keywords", ()))) for note in notes):
                return None
            return answer(topic, detect_language(question), facts)
    return None


def backup_answer(question, facts=DEFAULT_FACTS, items=()):
    """Best answer available when the AI cannot be reached."""
    saved = saved_answer(question, facts)
    if saved:
        return saved
    best = max(items, key=lambda item: score(question, item), default=None)  # the newest of the best
    points = score(question, best) if best else 0
    language = detect_language(question)
    if points >= 2:
        return text_for(best, language)
    text = _simplify(question)
    for topic, pattern in _LOOSE:
        if pattern.search(text):
            return answer(topic, language, facts)
    return text_for(best, language) if points else answer("unknown", language, facts)


# The AI mixes these up: it once wrote "Sadaasa", which is November, for September.
_OROMO_MONTHS = ("Amajjii, Guraandhala, Bitooteessa, Ebla, Caamsaa, Waxabajjii, Adoolessa, Hagayya, Fulbaana, "
                 "Onkololeessa, Sadaasa, Muddee")


def language_guide(question, facts=DEFAULT_FACTS):
    """Checked sentences in the visitor's language, so the AI copies good wording."""
    language = detect_language(question)
    if language == "en":
        return ""
    checked = "\n".join(f"- {answer(topic, language, facts)}" for topic in
                        ("location", "leaders", "contact", "focus", "boarding", "fees", "complaint"))
    months = f"The months January to December in Afaan Oromo are: {_OROMO_MONTHS}.\n" if language == "om" else ""
    return (f"The visitor writes in {'Amharic' if language == 'am' else 'Afaan Oromo'}. Answer in that language. "
            "Reuse these checked sentences word for word whenever they answer the question, "
            f"and keep people's names in Latin letters:\n{checked}\n{months}"
            f"Only when no fact above answers the question, say: {answer('unknown', language, facts)}")
