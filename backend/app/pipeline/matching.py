"""Product matching: platforms write the same item differently.

"Amul Taaza Toned Milk 500 ml" and "Amul Milk 500ml" must match,
but "Amul Milk 500ml" and "Amul Milk 1L" must never match.
Rule: pack size AND brand must be equal, then word overlap must be high enough.
"""
import re

UNITS = {"g": ("g", 1), "gm": ("g", 1), "kg": ("g", 1000), "ml": ("ml", 1),
         "l": ("ml", 1000), "ltr": ("ml", 1000), "litre": ("ml", 1000), "liter": ("ml", 1000)}
SIZE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(kg|gm|g|ml|litre|liter|ltr|l)\b")
FILLER = {"pack", "of", "pouch", "packet", "the", "fresh", "premium"}


def parse(name: str) -> tuple[tuple[str, float] | None, list[str]]:
    """Split a product name into (normalised size, words)."""
    text = name.lower()
    size = None
    found = SIZE_RE.search(text)
    if found:
        unit, factor = UNITS[found.group(2)]
        size = (unit, float(found.group(1)) * factor)
        text = text[:found.start()] + " " + text[found.end():]
    words = [w for w in re.findall(r"[a-z0-9]+", text) if w not in FILLER]
    return size, words


def score(a: str, b: str) -> float:
    size_a, words_a = parse(a)
    size_b, words_b = parse(b)
    if size_a != size_b or not words_a or not words_b or words_a[0] != words_b[0]:
        return 0.0
    # share of the shorter name's words found in the longer one
    common = set(words_a) & set(words_b)
    return len(common) / min(len(set(words_a)), len(set(words_b)))


def best_match(name: str, candidates: dict[int, str], threshold: float = 0.75) -> int | None:
    """Return the id of the best candidate, or None if nothing is close enough."""
    scored = [(score(name, other), pid) for pid, other in candidates.items()]
    top, pid = max(scored, default=(0.0, None))
    return pid if top >= threshold else None
