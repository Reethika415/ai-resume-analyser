"""Unit tests for the AI Resume Analyser.

Run from the project root with:  python -m unittest discover -s tests -v
"""

from __future__ import annotations

import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from analyser.analyse import analyse, extract_skills
from analyser.cli import main as cli_main
from analyser.taxonomy import TAXONOMY, all_skills
from analyser.text import (
    detect_contact,
    detect_sections,
    read_document,
    tfidf_cosine_similarity,
    tokenise,
)

ROOT = Path(__file__).resolve().parent.parent

RESUME = """
Priya Nair
priya.nair@example.com | +91 90000 11111
github.com/priya-nair | linkedin.com/in/priya-nair
EDUCATION
B.Tech Computer Science, 2024-2028
TECHNICAL SKILLS
Python, SQL, MongoDB, Git
PROJECTS
Built REST APIs in Python with MongoDB storage.
CERTIFICATIONS
MongoDB Basics, 2026
"""

JD = """
Software Engineer Intern. We need Python, SQL, Docker and React.
Experience with REST APIs, Git and MongoDB is required.
"""


class TestTokenise(unittest.TestCase):
    def test_lowercases_and_drops_stopwords(self) -> None:
        self.assertEqual(tokenise("The Python and the SQL"), ["python", "sql"])

    def test_keeps_skill_punctuation(self) -> None:
        tokens = tokenise("C++ and Node.js")
        self.assertIn("c++", tokens)
        self.assertIn("node.js", tokens)

    def test_empty_text(self) -> None:
        self.assertEqual(tokenise(""), [])


class TestExtractSkills(unittest.TestCase):
    def test_alias_matching(self) -> None:
        skills = extract_skills("I use JS, nodejs and Postgres daily.")
        self.assertIn("JavaScript", skills)
        self.assertIn("Node.js", skills)
        self.assertIn("PostgreSQL", skills)

    def test_java_does_not_match_inside_javascript(self) -> None:
        skills = extract_skills("JavaScript developer")
        self.assertIn("JavaScript", skills)
        self.assertNotIn("Java", skills)

    def test_overlapping_aliases_counted_once(self) -> None:
        # "node" is an alias inside "node.js"; one mention must count once.
        self.assertEqual(extract_skills("Node.js")["Node.js"], 1)

    def test_repeated_mentions_counted(self) -> None:
        self.assertEqual(extract_skills("Python, Python, Python")["Python"], 3)

    def test_taxonomy_size(self) -> None:
        self.assertGreaterEqual(len(all_skills()), 80)
        self.assertEqual(len(all_skills()), len(set(all_skills())))


class TestSimilarity(unittest.TestCase):
    def test_identical_texts_score_one(self) -> None:
        text = "python sql mongodb rest apis"
        self.assertAlmostEqual(tfidf_cosine_similarity(text, text), 1.0, places=6)

    def test_disjoint_texts_score_zero(self) -> None:
        self.assertEqual(
            tfidf_cosine_similarity("python sql", "cooking gardening painting"), 0.0
        )

    def test_similarity_in_bounds_and_symmetric(self) -> None:
        a, b = "python docker aws", "python kubernetes aws"
        self.assertTrue(0.0 < tfidf_cosine_similarity(a, b) < 1.0)
        self.assertAlmostEqual(
            tfidf_cosine_similarity(a, b), tfidf_cosine_similarity(b, a), places=9
        )

    def test_empty_text_scores_zero(self) -> None:
        self.assertEqual(tfidf_cosine_similarity("", "python"), 0.0)


class TestDetection(unittest.TestCase):
    def test_contact_detection(self) -> None:
        contact = detect_contact(RESUME)
        self.assertEqual(contact["email"], "priya.nair@example.com")
        self.assertIsNotNone(contact["phone"])
        self.assertEqual(contact["github"], "github.com/priya-nair")
        self.assertEqual(contact["linkedin"], "linkedin.com/in/priya-nair")

    def test_missing_contact_is_none(self) -> None:
        contact = detect_contact("No contact details here.")
        self.assertTrue(all(value is None for value in contact.values()))

    def test_section_detection(self) -> None:
        sections = detect_sections(RESUME)
        for section in ("education", "skills", "projects", "certifications"):
            self.assertTrue(sections[section], section)
        self.assertFalse(sections["achievements"])


class TestAnalyse(unittest.TestCase):
    def test_matched_and_missing_skills(self) -> None:
        report = analyse(RESUME, JD)
        self.assertIn("Python", report.matched_skills)
        self.assertIn("MongoDB", report.matched_skills)
        self.assertIn("Docker", report.missing_skills)
        self.assertIn("React", report.missing_skills)

    def test_score_bounds_and_breakdown(self) -> None:
        report = analyse(RESUME, JD)
        self.assertTrue(0.0 <= report.score <= 100.0)
        self.assertAlmostEqual(
            report.score, sum(report.score_breakdown.values()), delta=0.2
        )
        self.assertLessEqual(report.score_breakdown["skill_coverage"], 60.0)
        self.assertLessEqual(report.score_breakdown["text_similarity"], 25.0)
        self.assertLessEqual(report.score_breakdown["completeness"], 15.0)

    def test_perfect_match_scores_high(self) -> None:
        report = analyse(RESUME, "Python SQL MongoDB Git REST APIs")
        self.assertEqual(report.skill_coverage, 1.0)
        self.assertEqual(report.missing_skills, [])
        self.assertGreater(report.score, 75.0)

    def test_empty_inputs_raise(self) -> None:
        with self.assertRaises(ValueError):
            analyse("", JD)
        with self.assertRaises(ValueError):
            analyse(RESUME, "   ")

    def test_suggestions_mention_missing_skills_and_honesty(self) -> None:
        report = analyse(RESUME, JD)
        joined = " ".join(report.suggestions)
        self.assertIn("Docker", joined)
        self.assertIn("do not keyword-stuff", joined)

    def test_report_is_json_serialisable(self) -> None:
        payload = json.dumps(analyse(RESUME, JD).to_dict())
        self.assertIn('"score"', payload)


class TestSamplesAndCli(unittest.TestCase):
    def test_sample_files_end_to_end(self) -> None:
        resume = read_document(ROOT / "samples" / "sample_resume.txt")
        jd = read_document(ROOT / "samples" / "sample_jd.txt")
        report = analyse(resume, jd)
        self.assertIn("Python", report.matched_skills)
        self.assertIn("MongoDB", report.matched_skills)
        self.assertIn("React", report.missing_skills)
        self.assertTrue(0.0 < report.score < 100.0)

    def test_cli_json_output(self) -> None:
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            exit_code = cli_main(
                [
                    "--resume",
                    str(ROOT / "samples" / "sample_resume.txt"),
                    "--jd",
                    str(ROOT / "samples" / "sample_jd.txt"),
                    "--json",
                ]
            )
        self.assertEqual(exit_code, 0)
        payload = json.loads(buffer.getvalue())
        self.assertIn("matched_skills", payload)
        self.assertIn("score_breakdown", payload)

    def test_cli_missing_file_returns_error_code(self) -> None:
        exit_code = cli_main(
            ["--resume", "does-not-exist.txt", "--jd", "also-missing.txt"]
        )
        self.assertEqual(exit_code, 1)

    def test_unsupported_file_type(self) -> None:
        with self.assertRaises(ValueError):
            read_document(ROOT / "samples" / "resume.docx")


if __name__ == "__main__":
    unittest.main()
