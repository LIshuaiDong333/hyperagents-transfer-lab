"""Two synthetic text domains with distinct outputs, objectives and held-out records."""
from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import lru_cache
import hashlib
import random
import re
import unicodedata


def stream(*parts):
    key = "|".join(str(part) for part in parts).encode("utf-8")
    return random.Random(int.from_bytes(hashlib.sha256(key).digest(), "big"))


@dataclass(frozen=True)
class Case:
    id: str
    query: str
    answer: str
    choices: tuple = ()


# Every task policy is an executable subset in this fixed canonical order.
OPS = ("width", "case", "accent", "prefix", "suffix", "separators", "space",
       "initial_article", "leading_zero", "sort_terms")
MARKS = str.maketrans("aeiou", "áéíóú")
WIDE = str.maketrans("0123456789", "０１２３４５６７８９")
NUMBER = re.compile(r"\b0+(\d+)\b")
PREFIX = re.compile(r"^[^:]{1,10}:\s*")
SUFFIX = re.compile(r"\s*\[[^\]]{1,15}\]\s*$")


@lru_cache(maxsize=65536)
def apply(policy, value):
    for op in policy:
        if op == "width":
            value = unicodedata.normalize("NFKC", value)
        elif op == "case":
            value = value.casefold()
        elif op == "accent":
            value = "".join(c for c in unicodedata.normalize("NFD", value)
                            if not unicodedata.combining(c))
        elif op == "prefix":
            value = PREFIX.sub("", value)
        elif op == "suffix":
            value = SUFFIX.sub("", value)
        elif op == "separators":
            value = re.sub(r"[_–-]+", " ", value)
        elif op == "space":
            value = " ".join(value.split())
        elif op == "initial_article":
            value = re.sub(r"^(?:the|a|an)\s+", "", value, flags=re.IGNORECASE)
        elif op == "leading_zero":
            value = NUMBER.sub(r"\1", value)
        elif op == "sort_terms":
            value = " ".join(sorted(value.split()))
    return value


def cues(value):
    """Visible input features only; no generator-side noise labels reach the meta program."""
    return {
        "width": any("FULLWIDTH" in unicodedata.name(x, "") for x in value),
        "case": value != value.casefold(),
        "accent": any(unicodedata.combining(x) for x in unicodedata.normalize("NFD", value)),
        "prefix": bool(PREFIX.match(value)), "suffix": bool(SUFFIX.search(value)),
        "separators": bool(re.search(r"[_–-]", value)), "space": value != " ".join(value.split()),
        "initial_article": bool(re.match(r"^(the|a|an)\s", value, re.IGNORECASE)),
        "leading_zero": bool(NUMBER.search(value)),
        "sort_terms": value.split() != sorted(value.split()),
    }


def corrupt(rng, text, domain):
    if rng.random() < .26:
        text = text.translate(MARKS)
    if rng.random() < .33:
        text = text.upper()
    if rng.random() < .28:
        text = text.translate(WIDE)
    if rng.random() < .29:
        text = text.replace(" ", rng.choice(("_", "–")))
    if rng.random() < .22:
        text = "  " + text.replace(" ", "  ") + " "
    if rng.random() < .32:
        text = rng.choice(("ref: ", "id: ")) + text if domain == "source" else "title: " + text
    if rng.random() < .23:
        text += rng.choice((" [scan]", " [copy]"))
    return text


MATERIAL = ("clay", "glass", "paper", "linen", "ivory", "slate", "brass", "stone")
CITY = ("kelso", "avila", "petra", "osaka", "siena", "tunis", "essen", "leeds")
TITLES = ("Mica", "Opal", "Silt", "Reed", "Sail", "Lark", "Oak", "Stone")
FORMS = ("atlas", "index", "diary", "map", "review", "ledger", "notes", "cycle")
# Disjoint ranges ensure the same clean identifier/title cannot cross a split.
OFFSETS = {"train": 0, "validation": 100, "test": 200}


def cases(domain, split, n, seed):
    if domain not in ("source", "target") or n < 1 or n > 100:
        raise ValueError("Expected source/target and a split size from 1 to 100")
    offset = OFFSETS[split]
    rows = []
    for i in range(n):
        rng = stream(domain, split, i, seed)
        number = str(offset + i + 1)
        if domain == "source":
            target = f"{rng.choice(MATERIAL)} {rng.choice(CITY)} {number}"
            rows.append(Case(f"{domain}/{split}/{i}", corrupt(rng, target, domain), target))
        else:
            title, form = rng.choice(TITLES), rng.choice(FORMS)
            # Nearby catalogue entries vary in capitalization, word order, work type
            # or numeric form. Simplifying a distinguishing feature can create a tie.
            variants = [f"{title} {form} {number}", f"{form} {title} {number}",
                        f"The {title} {number}", f"{title}-{form} {number}",
                        f"{title} {form} 0{number}", f"{title} {form} {number}A"]
            rng.shuffle(variants)
            target = rng.choice(variants)
            rows.append(Case(f"{domain}/{split}/{i}", corrupt(rng, target, domain), target, tuple(variants)))
    return rows


@lru_cache(maxsize=65536)
def similarity(left, right):
    if left == right:
        return 1.
    return SequenceMatcher(None, left, right, autojunk=False).ratio()


def predict(policy, row):
    value = apply(policy, row.query)
    if not row.choices:
        return value
    # Stable ties keep the catalogue's original order, independently permuted per record.
    return max(row.choices, key=lambda choice: similarity(value, apply(policy, choice)))


def measure(task, rows):
    return tuple(predict(task, row) == row.answer for row in rows)
