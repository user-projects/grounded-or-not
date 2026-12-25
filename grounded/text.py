import re
from dataclasses import dataclass, field

STOPWORDS = set(
    """
    a an the this that these those it its they them their he she his her
    i we us our you your customer customers
    is are was were be been being am do does did has have had having
    can could will would shall should may might must
    of to in on at for from by with as into about up
    and or but if then than so also there here which who when where while
    get gets got offer offers offered provide provides provided
    s t re ve ll d m
    """.split()
)

NEGATORS = {"not", "no", "never", "cannot", "without", "non", "neither", "nor"}

SCOPE_BREAKS = {"but", "unless", "except", "however", "although", "if", "when"}

AUXILIARIES = set(
    """
    is are was were be can could will would shall should may might must
    do does did has have had cannot
    """.split()
)

NUMBER_WORDS = {
    word: str(value)
    for value, word in enumerate(
        """
        zero one two three four five six seven eight nine ten eleven twelve
        thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty
        """.split()
    )
}
NUMBER_WORDS.update(thirty="30", forty="40", fifty="50", sixty="60", ninety="90")

SYNONYMS = {
    "bought": "purchas",
    "buy": "purchas",
    "deliver": "ship",
    "delivery": "ship",
    "postage": "ship",
    "paid": "pay",
    "sent": "send",
    "cancellation": "cancel",
    "cancell": "cancel",
    "reimburs": "refund",
}

COURTESY = set(
    """
    hi hello hey thanks thank great good question hope help helps happy glad
    sorry please welcome sure course let know anything else reach out
    """.split()
)

UNIT_FILLERS = {"business", "working", "calendar", "full"}

TOKEN = re.compile(r"[$£€₹]?\d+(?:,\d{3})*(?:\.\d+)?%?|[a-z]+|[,;:()]")
NUMBER = re.compile(r"([$£€₹]?)(\d+(?:\.\d+)?)(%?)")
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
BLOCK_BREAK = re.compile(r"\n\s*\n|\n(?=\s*(?:[-*•]|\d+[.)])\s)")
BULLET = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")
JOINER = re.compile(r";\s+|,?\s+(?:and|but)\s+", re.IGNORECASE)


@dataclass(frozen=True)
class Features:
    terms: frozenset
    quantities: frozenset
    negated: frozenset
    labels: dict = field(default_factory=dict, compare=False)


def tokenize(text):
    text = text.lower().replace("’", "'")
    text = re.sub(r"\bcan't\b", "cannot", text)
    text = re.sub(r"\bwon't\b", "will not", text)
    text = re.sub(r"n't\b", " not", text)
    return [NUMBER_WORDS.get(token, token) for token in TOKEN.findall(text)]


def stem(word):
    if word in SYNONYMS:
        return SYNONYMS[word]
    base = word
    if base.endswith("ies") and len(base) > 4:
        base = base[:-3] + "y"
    elif re.search(r"(?:ss|x|sh|ch)es$", base):
        base = base[:-2]
    elif base.endswith("s") and not base.endswith("ss") and len(base) > 3:
        base = base[:-1]
    for suffix in ("able", "ment", "ing", "ed"):
        if base.endswith(suffix) and len(base) - len(suffix) >= 3:
            base = base[: -len(suffix)]
            if base[-1] == base[-2] and base[-1] not in "lsz":
                base = base[:-1]
            break
    if base.endswith("e") and len(base) > 4:
        base = base[:-1]
    return SYNONYMS.get(base, base)


def read_quantity(tokens, index):
    match = NUMBER.fullmatch(tokens[index].replace(",", ""))
    if not match:
        return None
    currency, value, percent = match.groups()
    value = float(value)
    if currency:
        return currency, value
    if percent:
        return "percent", value
    unit = ""
    for token in tokens[index + 1 : index + 3]:
        if token in UNIT_FILLERS:
            continue
        if token.isalpha() and token not in STOPWORDS:
            unit = stem(token)
        break
    if unit == "week":
        return "day", value * 7
    return unit, value


def extract(text):
    tokens = tokenize(text)
    terms, quantities, negated = set(), set(), set()
    units = set()
    labels = {}
    scope = 0
    for index, token in enumerate(tokens):
        quantity = read_quantity(tokens, index)
        if quantity:
            quantities.add(quantity)
            units.update({quantity[0], "week"} if quantity[0] == "day" else {quantity[0]})
        elif token in NEGATORS:
            scope = 3
        elif not token.isalpha() or token in SCOPE_BREAKS:
            scope = 0
        elif token not in STOPWORDS:
            term = stem(token)
            labels.setdefault(term, token)
            terms.add(term)
            if scope:
                negated.add(term)
                scope -= 1
    return Features(
        frozenset(terms - units), frozenset(quantities), frozenset(negated - units), labels
    )


def split_sentences(text):
    sentences = []
    for block in BLOCK_BREAK.split(text):
        block = " ".join(BULLET.sub("", block).split())
        sentences.extend(part for part in SENTENCE_END.split(block) if part)
    return sentences


def stands_alone(text, needs_subject):
    tokens = tokenize(text)
    window = tokens[1:6] if needs_subject else tokens
    if any(token in AUXILIARIES for token in window):
        return True
    return not needs_subject and any(token[-1].isdigit() for token in tokens)


def split_claims(answer):
    claims = []
    for sentence in split_sentences(answer):
        start = 0
        for joiner in JOINER.finditer(sentence):
            left = sentence[start : joiner.start()]
            right = sentence[joiner.end() :]
            if stands_alone(left, False) and stands_alone(right, True):
                claims.append(left.strip())
                start = joiner.end()
        claims.append(sentence[start:].strip())
    return claims


def is_courtesy(text):
    words = [t for t in tokenize(text) if t.isalpha() and t not in STOPWORDS]
    has_number = any(char.isdigit() for char in text)
    return text.endswith("?") or (not has_number and set(words) <= COURTESY)
