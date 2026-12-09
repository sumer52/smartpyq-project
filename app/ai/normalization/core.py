"""Conservative normalisation that must never merge different questions.

The engine keeps three text forms (roadmap phase 3):

``raw_text``       exactly what OCR or the PDF text layer produced
``reviewed_text``  what a human confirmed the question says
``normalized_text`` harmless formatting changes only

Normalisation here does only safe changes: unicode compatibility forms, smart
quotes, dashes, superscripts written as ``^n``, repeated whitespace, a leading
question number and a trailing "(5 marks)".  Numbers, operators, negations and
command verbs are treated as meaning-bearing and are compared separately, so
"Differentiate x^2" and "Integrate x^2" can never become the same question.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache
from enum import Enum
from typing import List, Sequence, Set


class CommandVerb(str, Enum):
    """Canonical task a question asks for."""

    DEFINE = "define"
    EXPLAIN = "explain"
    COMPARE = "compare"
    DERIVE = "derive"
    PROVE = "prove"
    SOLVE = "solve"
    DIFFERENTIATE = "differentiate"
    INTEGRATE = "integrate"
    LIST = "list"
    DRAW = "draw"
    IMPLEMENT = "implement"
    DISCUSS = "discuss"
    UNKNOWN = "unknown"


# Order matters: the most specific verb wins. A question that says both
# "explain" and "differentiate" is a differentiation task.
_VERB_PATTERNS: Sequence[tuple[CommandVerb, re.Pattern]] = (
    (CommandVerb.DIFFERENTIATE, re.compile(r"\b(differentiate|derivative of|d/dx|find the derivative)\b")),
    (CommandVerb.INTEGRATE, re.compile(r"\b(integrate|integral of|anti-?derivative|evaluate the integral)\b")),
    (CommandVerb.PROVE, re.compile(r"\b(prove|proof|show that|verify that|establish that)\b")),
    (CommandVerb.DERIVE, re.compile(r"\b(derive|derivation)\b")),
    (CommandVerb.COMPARE, re.compile(r"\b(compare|contrast|difference between|distinguish|distinguish between|versus|vs\.?)\b")),
    (CommandVerb.SOLVE, re.compile(r"\b(solve|calculate|compute|evaluate|find the value|determine the value|work out)\b")),
    (CommandVerb.IMPLEMENT, re.compile(r"\b(write (a )?(program|code|function|algorithm)|implement|program to|code for)\b")),
    (CommandVerb.DRAW, re.compile(r"\b(draw|sketch|plot|diagram|flow ?chart)\b")),
    (CommandVerb.LIST, re.compile(r"\b(list|enumerate|name the|give the names?)\b")),
    (CommandVerb.DISCUSS, re.compile(r"\b(discuss|elaborate|comment on|write a note on)\b")),
    (CommandVerb.EXPLAIN, re.compile(r"\b(explain|describe|illustrate|outline)\b")),
    (CommandVerb.DEFINE, re.compile(r"\b(define|definition of|what is|what are|state|give an account of)\b")),
)

# Superscript characters are folded to explicit powers BEFORE NFKC would turn
# them into plain digits and lose the exponent marker.
_SUPERSCRIPTS = {
    "\u2070": "^0", "\u00b9": "^1", "\u00b2": "^2", "\u00b3": "^3",
    "\u2074": "^4", "\u2075": "^5", "\u2076": "^6", "\u2077": "^7",
    "\u2078": "^8", "\u2079": "^9", "\u207b": "^-",
}
_SUBSCRIPTS = {
    "\u2080": "_0", "\u2081": "_1", "\u2082": "_2", "\u2083": "_3",
    "\u2084": "_4", "\u2085": "_5", "\u2086": "_6", "\u2087": "_7",
    "\u2088": "_8", "\u2089": "_9",
}

_OPERATOR_MAP = {
    "\u00d7": "*", "\u22c5": "*", "\u00b7": "*",
    "\u00f7": "/", "\u2212": "-", "\u2013": "-", "\u2014": "-",
    "\u2264": "<=", "\u2265": ">=", "\u2260": "!=",
    "\u221a": "sqrt", "\u2211": "sum", "\u222b": "integral",
    "\u2192": "->", "\u21d2": "=>",
}

_OPERATORS = ("+", "-", "*", "/", "^", "=", "<", ">", "<=", ">=", "!=", "sqrt")

_PREFIX_RE = re.compile(r"^\s*(?:q(?:uestion|ues)?\.?\s*)?\d{1,2}\s*[\.\)\]:\-]\s*", re.I)
_INLINE_SUB_RE = re.compile(r"^\s*[\(\[]?[a-hivx]{1,4}[\)\].]\s+", re.I)
_MARKS_RE = re.compile(r"[\(\[]\s*\d{1,3}\s*(?:marks?|mks?|m)\s*[\)\]]\s*$", re.I)
_TRAILING_SCHEME_RE = re.compile(r"\s*[\(\[]\s*\d+\s*[x\u00d7*]\s*\d+\s*=\s*\d+\s*(?:marks?)?\s*[\)\]]\s*$", re.I)
_WS_RE = re.compile(r"\s+")
_NUMBER_RE = re.compile(r"(?<!\w)-?\d+(?:\.\d+)?")
_WORD_RE = re.compile(r"[a-z][a-z0-9_]*")

# Concept groups used to stop a shared phrase from hiding a different entity.
# If A names one member and B names a different member of the same group, the
# pair is at most SAME_TOPIC, never a repeat. Phrases are checked longest
# first so "binary search tree" is not reduced to "binary tree".
CONCEPT_GROUPS = {
    "tree_type": ("binary search tree", "binary tree", "avl tree", "b-tree"),
    "sort_algorithm": ("quick sort", "quicksort", "merge sort", "mergesort",
                       "bubble sort", "insertion sort", "selection sort", "heap sort"),
    "tree_operation": ("insertion", "deletion", "traversal", "searching", "rotation"),
    "statistic": ("arithmetic mean", "geometric mean", "median", "mode", "mean"),
    "calculus_operation": ("differentiation", "integration", "derivative", "integral"),
    "linear_structure": ("linked list", "stack", "queue", "array"),
}


@lru_cache(maxsize=10000)
def _concept_values(text: str) -> tuple:
    """Tuple of (group, phrase) pairs; cached because pair scoring is hot."""
    normal = normalize_text(text)
    remaining = normal
    values = {}
    for group, phrases in CONCEPT_GROUPS.items():
        for phrase in sorted(phrases, key=len, reverse=True):
            if re.search(r"\b" + re.escape(phrase) + r"\b", remaining):
                values[group] = phrase
                remaining = re.sub(r"\b" + re.escape(phrase) + r"\b", " ", remaining)
                break
    return tuple(values.items())
_STOPWORDS = {
    "the", "a", "an", "of", "in", "on", "and", "or", "to", "for", "with",
    "is", "are", "was", "were", "be", "been", "by", "from", "as", "at",
    "how", "what", "which", "why", "explain", "define", "describe",
    "discuss", "state", "give", "write", "short", "note", "answer",
}


@lru_cache(maxsize=10000)
def normalize_text(text: str) -> str:
    """Return the safe ``normalized_text`` form. Never removes meaning."""
    value = text or ""
    for char, repl in {**_SUPERSCRIPTS, **_SUBSCRIPTS, **_OPERATOR_MAP}.items():
        value = value.replace(char, repl)
    value = unicodedata.normalize("NFKC", value)
    value = (
        value.replace("\u2018", "'").replace("\u2019", "'")
        .replace("\u201c", '"').replace("\u201d", '"')
        .replace("\u00a0", " ")
    )
    # Quotation marks and apostrophes are formatting for matching purposes.
    # Both sides lose them, so "O' Henry" and "O Henry" compare equal.
    value = re.sub(r"[\"'`\u00b4]", "", value)
    value = _TRAILING_SCHEME_RE.sub(" ", value)
    value = _MARKS_RE.sub(" ", value)
    value = value.lower().strip()
    value = _PREFIX_RE.sub("", value, count=1)
    value = _INLINE_SUB_RE.sub("", value, count=1)
    value = _WS_RE.sub(" ", value).strip(" .;:")
    return value


# Backwards-compatible alias used by the existing extractor.
canonical_normalized = normalize_text


def numbers(text: str) -> List[str]:
    """Numeric tokens in the question, in order. ``x^2`` counts as number 2."""
    normal = normalize_text(text)
    found = []
    for match in _NUMBER_RE.finditer(normal):
        value = match.group(0)
        if value not in found:
            found.append(value)
    return found


def operators(text: str) -> List[str]:
    """Mathematical operators that appear in the question.

    A hyphen inside a word ("well-known") is punctuation, not subtraction, so
    "-" only counts when a space or digit sits on both sides.
    """
    normal = normalize_text(text)
    found: List[str] = []
    if "<=" in normal:
        found.append("<=")
    if ">=" in normal:
        found.append(">=")
    if "!=" in normal:
        found.append("!=")
    if "+" in normal:
        found.append("+")
        # Subtraction: a hyphen after a space, digit or bracket, followed by a
    # value. A hyphen inside a word ("well-known") is punctuation.
    if re.search(r"(?:^|[\s\d\)])-\s*(?:\d|[xyz](?![a-z])|\()", normal) or re.search(r"\bminus\b", normal):
        found.append("-")
    if "*" in normal or "×" in normal:
        found.append("*")
    if re.search(r"\d\s*/\s*\d|\bdivided by\b", normal):
        found.append("/")
    if "^" in normal:
        found.append("^")
    if re.search(r"\bsqrt\b|\broot of\b", normal):
        found.append("sqrt")
    return sorted(set(found))


def command_verb(text: str) -> CommandVerb:
    normal = normalize_text(text)
    for verb, pattern in _VERB_PATTERNS:
        if pattern.search(normal):
            return verb
    return CommandVerb.UNKNOWN


def token_set(text: str) -> Set[str]:
    """Content tokens, for overlap features only (never for equality)."""
    normal = normalize_text(text)
    return {w for w in _WORD_RE.findall(normal) if w not in _STOPWORDS}


def negations(text: str) -> List[str]:
    normal = normalize_text(text)
    return re.findall(r"\b(not|no|never|cannot|can't|without|none|neither|nor)\b", normal)


@dataclass(frozen=True)
class MeaningFeatures:
    """Meaning-bearing features compared by the repetition engine."""

    normalized: str
    numbers: List[str] = field(default_factory=list)
    operators: List[str] = field(default_factory=list)
    verb: str = CommandVerb.UNKNOWN.value
    negations: List[str] = field(default_factory=list)
    tokens: List[str] = field(default_factory=list)


@lru_cache(maxsize=10000)
def meaning_features(text: str) -> MeaningFeatures:
    return MeaningFeatures(
        normalized=normalize_text(text),
        numbers=numbers(text),
        operators=operators(text),
        verb=command_verb(text).value,
        negations=negations(text),
        tokens=sorted(token_set(text)),
    )


def meaning_conflicts(left: str, right: str) -> List[str]:
    """Reasons two questions cannot be treated as repeats.

    Empty list = no detected meaning conflict (lexical evidence still decides).
    """
    a, b = meaning_features(left), meaning_features(right)
    conflicts: List[str] = []
    if a.numbers != b.numbers:
        conflicts.append(f"different numerical values: {a.numbers} vs {b.numbers}")
    if a.operators != b.operators:
        conflicts.append(f"different mathematical operators: {a.operators} vs {b.operators}")
    if a.verb != b.verb and CommandVerb.UNKNOWN.value not in (a.verb, b.verb):
        conflicts.append(f"different requested task: {a.verb} vs {b.verb}")
    if bool(a.negations) != bool(b.negations):
        conflicts.append("one question is negated and the other is not")
    concepts_a, concepts_b = dict(_concept_values(left)), dict(_concept_values(right))
    for group in set(concepts_a) & set(concepts_b):
        if concepts_a[group] != concepts_b[group]:
            conflicts.append(
                f"different key concept: {concepts_a[group]} vs {concepts_b[group]}"
            )
    return conflicts
