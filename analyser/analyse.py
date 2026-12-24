"""Core analysis: skill extraction, transparent scoring and suggestions.

Scoring model (100 points, deliberately simple and explainable):

* Skill coverage — 60 points: share of the job description's skills that
  also appear in the resume.
* Text similarity — 25 points: TF-IDF cosine similarity between the resume
  and the job description, scaled to 25.
* Completeness — 15 points: contact details and standard sections a
  recruiter (or an ATS) expects to find.

Every component is reported separately so the total can always be explained
line by line — there is no hidden model and no fabricated metric.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

from .taxonomy import TAXONOMY, skill_category
from .text import detect_contact, detect_sections, tfidf_cosine_similarity

MAX_SKILL_POINTS = 60.0
MAX_SIMILARITY_POINTS = 25.0
MAX_COMPLETENESS_POINTS = 15.0

# Completeness rubric; the values sum to MAX_COMPLETENESS_POINTS.
_COMPLETENESS_RUBRIC: dict[str, float] = {
    "email": 2.0,
    "phone": 1.0,
    "github": 2.0,
    "linkedin": 1.0,
    "education": 2.0,
    "skills": 2.0,
    "projects": 3.0,
    "experience_or_credentials": 2.0,  # experience, certifications or achievements
}
assert sum(_COMPLETENESS_RUBRIC.values()) == MAX_COMPLETENESS_POINTS


def _alias_pattern(alias: str) -> re.Pattern[str]:
    """Compile a boundary-aware pattern for one skill alias.

    ``(?<![a-z0-9])`` / ``(?![a-z0-9])`` are used instead of ``\\b`` so that
    aliases ending in symbols (``c++``, ``c#``, ``.net``) still match
    correctly while ``java`` does not match inside ``javascript``.
    """
    return re.compile(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])", re.IGNORECASE)


_ALIAS_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (skill, _alias_pattern(alias))
    for skills in TAXONOMY.values()
    for skill, aliases in skills.items()
    for alias in aliases
]


def extract_skills(text: str) -> dict[str, int]:
    """Return ``{canonical skill: mention count}`` found in *text*.

    Mentions of different aliases of the same skill are added together, and
    overlapping alias matches (for example "node" inside "node.js") are
    de-duplicated by character span so one mention is never counted twice.
    """
    spans_by_skill: dict[str, list[tuple[int, int]]] = {}
    for skill, pattern in _ALIAS_PATTERNS:
        for match in pattern.finditer(text):
            spans_by_skill.setdefault(skill, []).append(match.span())

    counts: dict[str, int] = {}
    for skill, spans in spans_by_skill.items():
        # Keep only maximal spans: drop a span contained within another.
        unique = sorted(set(spans), key=lambda span: (span[0], -(span[1] - span[0])))
        kept: list[tuple[int, int]] = []
        for span in unique:
            if any(start <= span[0] and span[1] <= end for start, end in kept):
                continue
            kept.append(span)
        counts[skill] = len(kept)
    return counts


@dataclass
class AnalysisReport:
    """Structured result of analysing one resume against one job description."""

    score: float
    score_breakdown: dict[str, float]
    skill_coverage: float  # fraction of JD skills present in the resume, 0..1
    text_similarity: float  # TF-IDF cosine similarity, 0..1
    matched_skills: list[str]
    missing_skills: list[str]
    extra_skills: list[str]  # in the resume but not asked for in the JD
    matched_by_category: dict[str, list[str]]
    missing_by_category: dict[str, list[str]]
    contact: dict[str, str | None]
    sections: dict[str, bool]
    suggestions: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        """Return a JSON-serialisable dictionary of the report."""
        return asdict(self)


def _group_by_category(skills: list[str]) -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = {}
    for skill in skills:
        grouped.setdefault(skill_category(skill), []).append(skill)
    return grouped


def _completeness_points(
    contact: dict[str, str | None], sections: dict[str, bool]
) -> float:
    points = 0.0
    for key in ("email", "phone", "github", "linkedin"):
        if contact.get(key):
            points += _COMPLETENESS_RUBRIC[key]
    for key in ("education", "skills", "projects"):
        if sections.get(key):
            points += _COMPLETENESS_RUBRIC[key]
    if sections.get("experience") or sections.get("certifications") or sections.get(
        "achievements"
    ):
        points += _COMPLETENESS_RUBRIC["experience_or_credentials"]
    return points


def _build_suggestions(
    missing: list[str],
    contact: dict[str, str | None],
    sections: dict[str, bool],
    similarity: float,
    coverage: float,
) -> list[str]:
    suggestions: list[str] = []
    if missing:
        shown = ", ".join(missing[:6])
        suggestions.append(
            f"Missing skills the job asks for: {shown}. "
            "Add only the ones you can genuinely evidence with a project, "
            "course or internship — do not keyword-stuff."
        )
    if coverage < 0.5:
        suggestions.append(
            "Skill coverage is below 50%: consider whether this role matches "
            "your current stack, or build one focused project covering the "
            "top missing skills before applying."
        )
    if similarity < 0.25:
        suggestions.append(
            "Overall wording overlap with the job description is low. Mirror "
            "the JD's exact terms for skills you already have (for example "
            "'REST APIs' instead of 'web services') so ATS keyword matching "
            "can find them."
        )
    for key, label in (
        ("email", "a personal email address"),
        ("phone", "a phone number"),
        ("github", "a GitHub profile link"),
        ("linkedin", "a LinkedIn profile link"),
    ):
        if not contact.get(key):
            suggestions.append(f"Add {label} to the header.")
    for section in ("education", "skills", "projects"):
        if not sections.get(section):
            suggestions.append(f"No {section} section was detected — add one.")
    if not (
        sections.get("experience")
        or sections.get("certifications")
        or sections.get("achievements")
    ):
        suggestions.append(
            "No experience, certifications or achievements section was "
            "detected — internships, hackathons and verified certificates "
            "all count here."
        )
    suggestions.append(
        "Quantify project bullets where you honestly can (records handled, "
        "users, latency, accuracy) and link each project to its GitHub repo."
    )
    return suggestions


def analyse(resume_text: str, job_description_text: str) -> AnalysisReport:
    """Analyse *resume_text* against *job_description_text*.

    Raises ``ValueError`` if either input is empty, so callers never receive
    a meaningless score for blank input.
    """
    if not resume_text.strip():
        raise ValueError("Resume text is empty.")
    if not job_description_text.strip():
        raise ValueError("Job description text is empty.")

    resume_skills = extract_skills(resume_text)
    jd_skills = extract_skills(job_description_text)

    matched = sorted(set(resume_skills) & set(jd_skills))
    missing = sorted(set(jd_skills) - set(resume_skills))
    extra = sorted(set(resume_skills) - set(jd_skills))

    coverage = len(matched) / len(jd_skills) if jd_skills else 0.0
    similarity = tfidf_cosine_similarity(resume_text, job_description_text)
    contact = detect_contact(resume_text)
    sections = detect_sections(resume_text)

    skill_points = MAX_SKILL_POINTS * coverage
    similarity_points = MAX_SIMILARITY_POINTS * similarity
    completeness_points = _completeness_points(contact, sections)
    score = skill_points + similarity_points + completeness_points

    return AnalysisReport(
        score=round(score, 1),
        score_breakdown={
            "skill_coverage": round(skill_points, 1),
            "text_similarity": round(similarity_points, 1),
            "completeness": round(completeness_points, 1),
        },
        skill_coverage=round(coverage, 3),
        text_similarity=round(similarity, 3),
        matched_skills=matched,
        missing_skills=missing,
        extra_skills=extra,
        matched_by_category=_group_by_category(matched),
        missing_by_category=_group_by_category(missing),
        contact=contact,
        sections=sections,
        suggestions=_build_suggestions(
            missing, contact, sections, similarity, coverage
        ),
    )
