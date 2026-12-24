"""Text utilities: tokenisation, TF-IDF similarity, contact/section detection.

Everything here is implemented with the standard library only.  TF-IDF and
cosine similarity are written from scratch (rather than imported from
scikit-learn) so the maths is small, visible and explainable in an interview.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from pathlib import Path

STOPWORDS: frozenset[str] = frozenset(
    """
    a an and are as at be by for from has have in into is it its of on or
    our that the their this to we will with you your who can all any per
    work working team teams experience years year strong good ability
    skills skill knowledge including using use used related role job
    candidate candidates responsibilities requirements required preferred
    """.split()
)

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9+#.]*")
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"(?:\+\d{1,3}[\s-]?)?(?:\d[\s-]?){9,}\d")
_GITHUB_RE = re.compile(r"github\.com/[A-Za-z0-9_.-]+", re.IGNORECASE)
_LINKEDIN_RE = re.compile(r"linkedin\.com/in/[A-Za-z0-9_.-]+", re.IGNORECASE)

SECTION_KEYWORDS: dict[str, tuple[str, ...]] = {
    "education": ("education", "academic background", "b.e.", "b.tech", "bachelor"),
    "skills": ("technical skills", "skills", "technologies", "tech stack"),
    "projects": ("projects", "project", "capstone"),
    "experience": ("experience", "internship", "intern", "employment", "work history"),
    "certifications": ("certifications", "certification", "certificates", "credentials"),
    "achievements": ("achievements", "achievement", "awards", "honours", "honors"),
}


def tokenise(text: str) -> list[str]:
    """Lowercase *text* and split it into meaningful tokens.

    Stopwords and one-character tokens are dropped; tokens such as ``c++``
    and ``node.js`` keep their punctuation because it is part of the name.
    """
    tokens = []
    for token in _TOKEN_RE.findall(text.lower()):
        token = token.strip(".")
        if len(token) < 2 or token in STOPWORDS:
            continue
        tokens.append(token)
    return tokens


def _tfidf_vector(tokens: list[str], idf: dict[str, float]) -> dict[str, float]:
    """Build a TF-IDF vector for one document.

    Term frequency uses sublinear scaling (``1 + log(count)``) so repeating a
    keyword many times cannot dominate the score — a deliberate anti
    keyword-stuffing choice.
    """
    counts = Counter(tokens)
    return {
        term: (1.0 + math.log(count)) * idf.get(term, 0.0)
        for term, count in counts.items()
    }


def tfidf_cosine_similarity(text_a: str, text_b: str) -> float:
    """Return TF-IDF cosine similarity between two texts, in ``[0, 1]``.

    With two documents, inverse document frequency is
    ``log((1 + N) / (1 + df)) + 1`` (the smoothed form scikit-learn uses),
    where ``N`` is the number of documents and ``df`` is how many of them
    contain the term.  Terms shared by both documents therefore weigh less
    than terms unique to one of them.
    """
    tokens_a, tokens_b = tokenise(text_a), tokenise(text_b)
    if not tokens_a or not tokens_b:
        return 0.0

    documents = [set(tokens_a), set(tokens_b)]
    vocabulary = documents[0] | documents[1]
    idf = {
        term: math.log((1 + len(documents)) / (1 + sum(term in doc for doc in documents)))
        + 1.0
        for term in vocabulary
    }

    vec_a = _tfidf_vector(tokens_a, idf)
    vec_b = _tfidf_vector(tokens_b, idf)
    dot = sum(vec_a[term] * vec_b.get(term, 0.0) for term in vec_a)
    norm_a = math.sqrt(sum(value * value for value in vec_a.values()))
    norm_b = math.sqrt(sum(value * value for value in vec_b.values()))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return max(0.0, min(1.0, dot / (norm_a * norm_b)))


def detect_contact(text: str) -> dict[str, str | None]:
    """Detect email, phone, GitHub and LinkedIn details in *text*."""
    email = _EMAIL_RE.search(text)
    phone = _PHONE_RE.search(text)
    github = _GITHUB_RE.search(text)
    linkedin = _LINKEDIN_RE.search(text)
    return {
        "email": email.group(0) if email else None,
        "phone": phone.group(0).strip() if phone else None,
        "github": github.group(0) if github else None,
        "linkedin": linkedin.group(0) if linkedin else None,
    }


def detect_sections(text: str) -> dict[str, bool]:
    """Return which standard resume sections appear to be present.

    Keywords are matched on word boundaries so that, for example, the word
    "internal" does not falsely trigger the experience keyword "intern".
    """
    lowered = text.lower()
    return {
        section: any(
            re.search(rf"(?<![a-z]){re.escape(keyword)}(?![a-z])", lowered)
            for keyword in keywords
        )
        for section, keywords in SECTION_KEYWORDS.items()
    }


def read_document(path: str | Path) -> str:
    """Read a resume/JD file as text.

    ``.txt`` and ``.md`` files are read directly.  ``.pdf`` files need the
    optional ``pypdf`` package; a clear error is raised when it is missing
    rather than silently returning empty text.
    """
    file_path = Path(path)
    suffix = file_path.suffix.lower()
    if suffix in {".txt", ".md", ""}:
        return file_path.read_text(encoding="utf-8", errors="replace")
    if suffix == ".pdf":
        try:
            from pypdf import PdfReader  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError(
                "Reading PDF files needs the optional 'pypdf' package. "
                "Install it with: pip install pypdf"
            ) from exc
        reader = PdfReader(str(file_path))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    raise ValueError(f"Unsupported file type: {suffix or '(none)'} — use .txt, .md or .pdf")
