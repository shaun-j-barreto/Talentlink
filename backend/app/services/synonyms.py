from __future__ import annotations

from .normalize import normalize_text

# Small, curated map. Keep entries as phrases; expansion is used for local
# matching only, never to fan out extra portal requests.
SYNONYMS: dict[str, tuple[str, ...]] = {
    "k8s": ("kubernetes",),
    "kubernetes": ("k8s",),
    "sre": ("site reliability", "site reliability engineer"),
    "devops": ("dev ops",),
    "frontend": ("front end", "front-end"),
    "front end": ("frontend",),
    "backend": ("back end", "back-end"),
    "back end": ("backend",),
    "js": ("javascript",),
    "javascript": ("js",),
    "ts": ("typescript",),
    "typescript": ("ts",),
    "ml": ("machine learning",),
    "machine learning": ("ml",),
    "aws": ("amazon web services",),
    "gcp": ("google cloud", "google cloud platform"),
    "ci cd": ("continuous integration", "continuous delivery"),
    "postgres": ("postgresql",),
    "postgresql": ("postgres",),
    "qa": ("quality assurance",),
    "ux": ("user experience",),
    "ui": ("user interface",),
    "hr": ("human resources",),
}


def synonym_variants(phrase: str | None) -> list[str]:
    key = normalize_text(phrase)
    if not key:
        return []
    variants = [phrase] if phrase else []
    for value in SYNONYMS.get(key, ()):
        if value not in variants:
            variants.append(value)
    return variants


def expand_token(token: str) -> list[str]:
    key = normalize_text(token)
    if not key:
        return []
    values = [key]
    for value in SYNONYMS.get(key, ()):
        normalized = normalize_text(value)
        if normalized and normalized not in values:
            values.append(normalized)
    return values


__all__ = ["SYNONYMS", "expand_token", "synonym_variants"]
