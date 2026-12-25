from dataclasses import asdict, dataclass, field

from .text import extract, is_courtesy, split_claims, split_sentences

SUPPORTED = "supported"
PARTIAL = "partial"
UNSUPPORTED = "unsupported"
CONTRADICTED = "contradicted"
OFF_TOPIC = "off_topic"
NOT_A_CLAIM = "not_a_claim"

GROUNDED = "grounded"
PARTLY_GROUNDED = "partly_grounded"
NOT_GROUNDED = "not_grounded"

PARTIAL_COVERAGE = 0.5
CONFLICT_COVERAGE = 0.6


@dataclass
class ClaimResult:
    claim: str
    verdict: str
    reason: str
    evidence: str = ""
    missing: list = field(default_factory=list)


@dataclass
class Report:
    overall: str
    claims: list
    missing_facts: list = field(default_factory=list)

    def to_dict(self):
        return asdict(self)


def show_quantity(quantity, labels):
    unit, value = quantity
    if unit in "$£€₹" and unit:
        return f"{unit}{value:g}"
    if unit == "percent":
        return f"{value:g}%"
    return f"{value:g} {labels.get(unit, unit)}".strip()


def quantity_conflicts(claim, source):
    conflicts = []
    for unit, value in sorted(claim.quantities - source.quantities):
        stated = sorted(q for q in source.quantities if q[0] == unit)
        if unit and stated:
            conflicts.append(((unit, value), stated))
    return conflicts


def compare(claim_text, claim, source_text, source):
    shared = claim.terms & source.terms
    missing_terms = sorted(claim.terms - source.terms)
    missing_quantities = sorted(claim.quantities - source.quantities)
    size = len(claim.terms) + len(claim.quantities)
    matched = len(shared) + len(claim.quantities & source.quantities)
    coverage = matched / size
    topic = len(shared) / len(claim.terms) if claim.terms else 0
    missing = [claim.labels[term] for term in missing_terms]
    missing += [show_quantity(q, claim.labels) for q in missing_quantities]

    def result(verdict, reason):
        return coverage, ClaimResult(claim_text, verdict, reason, source_text, missing)

    if topic >= CONFLICT_COVERAGE:
        conflicts = quantity_conflicts(claim, source)
        if conflicts:
            said, stated = conflicts[0]
            expected = " or ".join(show_quantity(q, source.labels) for q in stated)
            return result(
                CONTRADICTED,
                f"answer says {show_quantity(said, claim.labels)}, reference says {expected}",
            )
        claim_negated = claim.negated & shared
        source_negated = source.negated & shared
        if bool(claim_negated) != bool(source_negated):
            words = ", ".join(
                claim.labels[term] for term in sorted(claim_negated | source_negated)
            )
            return result(CONTRADICTED, f"one side negates: {words}")
    if not missing:
        return result(SUPPORTED, "every term and number is in one reference sentence")
    if coverage >= PARTIAL_COVERAGE:
        return result(PARTIAL, "not found in the reference sentence: " + ", ".join(missing))
    return result(UNSUPPORTED, "no reference sentence covers this")


def check_claim(claim_text, sources):
    if is_courtesy(claim_text):
        return ClaimResult(claim_text, NOT_A_CLAIM, "greeting, courtesy or question")
    claim = extract(claim_text)
    if not claim.terms and not claim.quantities:
        return ClaimResult(claim_text, UNSUPPORTED, "nothing specific enough to check")
    known_terms = set().union(*(features.terms for _, features in sources))
    known_quantities = set().union(*(features.quantities for _, features in sources))
    if not claim.terms & known_terms and not claim.quantities & known_quantities:
        return ClaimResult(
            claim_text, OFF_TOPIC, "shares no terms or numbers with the reference"
        )
    compared = [compare(claim_text, claim, text, features) for text, features in sources]
    _, best = max(
        compared, key=lambda item: (item[1].verdict == SUPPORTED, item[0])
    )
    if best.verdict == UNSUPPORTED:
        best.evidence = ""
    return best


def read_sources(text):
    sources = [(sentence, extract(sentence)) for sentence in split_sentences(text)]
    if not sources:
        raise ValueError("The reference text is empty.")
    return sources


def summarize(results):
    verdicts = [r.verdict for r in results if r.verdict != NOT_A_CLAIM]
    if verdicts and all(v == SUPPORTED for v in verdicts):
        return GROUNDED
    if CONTRADICTED in verdicts or not {SUPPORTED, PARTIAL} & set(verdicts):
        return NOT_GROUNDED
    return PARTLY_GROUNDED


def find_missing_facts(answer, required_facts):
    sources = [(claim, extract(claim)) for claim in split_claims(answer)]
    if not sources:
        return list(required_facts)
    return [
        fact
        for fact in required_facts
        if check_claim(fact, sources).verdict != SUPPORTED
    ]


def check_answer(reference, answer, required_facts=()):
    sources = read_sources(reference)
    claims = split_claims(answer)
    if not claims:
        raise ValueError("The answer text is empty.")
    results = [check_claim(claim, sources) for claim in claims]
    return Report(
        summarize(results), results, find_missing_facts(answer, required_facts)
    )
