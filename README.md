# AI Resume Analyser

A transparent resume-vs-job-description matcher built with the **Python 3
standard library only** — no `pip install` needed to run it.

Paste (or load) a resume and a job description, and it reports:

- a **score out of 100 with a full breakdown** (no black box),
- **matched, missing and extra skills**, extracted against a taxonomy of
  80 skills with aliases (so `JS`, `nodejs` and `Postgres` are understood),
- **TF-IDF cosine similarity** between the two documents, implemented from
  scratch,
- detected **resume sections** and **contact details** (email, phone,
  GitHub, LinkedIn),
- concrete, honest **improvement suggestions**,
- a **JSON report** for programmatic use.

## Why this project?

Students tailor resumes for every application, but most "ATS score" tools
are opaque: they give a number with no explanation, which encourages
keyword stuffing. This analyser takes the opposite approach — every point
in the score is accounted for, missing skills are named, and the
suggestions explicitly say to add only skills you can genuinely evidence.

## Architecture

```
                 +----------------------+
  resume text -->|                      |
                 |   analyser.analyse   |-- matched / missing / extra skills
  job desc.  -->|                      |-- score breakdown (60 + 25 + 15)
                 +----------+-----------+-- sections, contact, suggestions
                            |
        +-------------------+-------------------+
        |                   |                   |
  analyser.taxonomy   analyser.text     analyser.storage
  80 skills +         tokeniser,        optional MongoDB
  aliases, grouped    TF-IDF cosine,    Atlas persistence
  by category         section/contact   (only if MONGODB_URI
                      detection         is set + pymongo)
                            |
                 +----------+-----------+
                 |                      |
           analyser.cli             app.py
           command line             web UI (http.server,
           human / JSON output      inline CSS, no frameworks)
```

## How the scoring works

```
score = 60 x skill_coverage + 25 x text_similarity + completeness (max 15)
```

- **Skill coverage (60)** — fraction of the job description's skills that
  also appear in the resume. Skills are extracted by alias-aware,
  boundary-aware matching against the taxonomy in `analyser/taxonomy.py`,
  so `Java` never matches inside `JavaScript`, and `Node.js` is counted
  once, not twice via its `node` alias.
- **Text similarity (25)** — TF-IDF cosine similarity between resume and
  JD, implemented from scratch in `analyser/text.py`. Term frequency uses
  sublinear scaling (`1 + log(count)`), so repeating a keyword cannot
  inflate the score.
- **Completeness (15)** — email (2), phone (1), GitHub (2), LinkedIn (1),
  education section (2), skills section (2), projects section (3), and
  experience/certifications/achievements (2).

## Quickstart

Requires Python 3.10+. No dependencies for the core.

### Command line

```bash
python -m analyser.cli --resume samples/sample_resume.txt --jd samples/sample_jd.txt
python -m analyser.cli --resume samples/sample_resume.txt --jd samples/sample_jd.txt --json
```

Sample output (measured on the included sample files):

```
Overall score: 47.0 / 100
  Skill coverage    27.5 / 60  (46% of JD skills matched)
  Text similarity    4.5 / 25  (TF-IDF cosine 0.180)
  Completeness      15.0 / 15

Matched skills (11): AWS, Docker, Flask, Git, GitHub, Linux,
  Machine Learning, MongoDB, Python, REST APIs, SQL
Missing skills (13): Algorithms, CI/CD, Data Structures, FastAPI,
  Kubernetes, PostgreSQL, RAG, React, Redis, System Design,
  TypeScript, Unit Testing, Vector Search
```

The sample resume is fictional and deliberately imperfect against the
sample SDE-intern JD, so the missing-skills list is long enough to be
useful.

### Web UI

```bash
python app.py
# open http://127.0.0.1:8000
```

Paste a resume and a job description; the page shows the score, breakdown
bars, matched/missing/extra skill chips and suggestions. It uses only
`http.server` with inline CSS — no JavaScript frameworks. Set `PORT` to
use a different port.

## Optional extras

Install only if you want them:

```bash
pip install -r requirements.txt   # pypdf + pymongo
```

- **PDF resumes** — with `pypdf` installed, `--resume resume.pdf` works.
  Without it, `.txt`/`.md` input works and PDF input fails with a clear
  message instead of silently returning nothing.
- **MongoDB Atlas persistence** — with `pymongo` installed and
  `MONGODB_URI` set, each analysis can be saved to the
  `ai_resume_analyser.analyses` collection (CLI: add `--save`; the web UI
  saves automatically when configured). Without either, storage is a
  no-op and everything else works unchanged. This is useful for tracking
  how a resume's score improves across versions.

## Project structure

```
ai-resume-analyser/
├── analyser/
│   ├── __init__.py      # public API: analyse, extract_skills, AnalysisReport
│   ├── taxonomy.py      # 80 skills, aliases, categories
│   ├── text.py          # tokeniser, TF-IDF cosine, section/contact detection
│   ├── analyse.py       # skill extraction, scoring, suggestions
│   ├── storage.py       # optional MongoDB persistence
│   └── cli.py           # command-line interface
├── app.py               # web UI (http.server, inline CSS)
├── samples/
│   ├── sample_resume.txt
│   └── sample_jd.txt
├── tests/
│   └── test_analyser.py # 25 unittest tests
├── requirements.txt     # optional extras only
├── LICENSE              # MIT
└── README.md
```

## Testing

```bash
python -m unittest discover -s tests -v
```

25 tests cover tokenisation, alias matching (including the
Java/JavaScript and Node.js overlap cases), TF-IDF similarity properties,
scoring bounds and breakdown sums, section/contact detection, suggestion
content, JSON serialisation, the CLI, and the sample files end to end.

## Interview talking points

- **Why a taxonomy instead of an LLM?** Deterministic, auditable and free
  to run. Every matched skill can be traced to an alias in
  `taxonomy.py`. An LLM would be non-deterministic and hard to unit-test.
- **Why implement TF-IDF from scratch?** It is ~30 lines, removes the
  scikit-learn dependency, and forces understanding of IDF weighting and
  cosine similarity instead of treating them as magic.
- **Anti-gaming choices:** sublinear term frequency stops keyword
  stuffing from inflating similarity; overlapping aliases are
  de-duplicated by character span; suggestions tell users to add only
  skills they can evidence.
- **Boundary-aware matching:** plain `\b` regex boundaries fail for
  skills ending in symbols (`C++`, `C#`, `.NET`), so the patterns use
  lookarounds on alphanumeric characters instead.
- **Graceful optionality:** PDF reading and MongoDB storage are optional
  extras detected at runtime; the core never crashes because an optional
  package is missing.
- **Known limitation:** with only two documents, IDF has limited
  discriminating power, so similarity is a supporting signal (25 points),
  while explicit skill coverage carries the score (60 points).

## Roadmap

- [ ] Weighted skills (required vs nice-to-have sections in the JD)
- [ ] DOCX resume input
- [ ] Per-section similarity (projects vs JD responsibilities)
- [ ] Score history chart in the web UI when MongoDB is configured
- [ ] Skill taxonomy loaded from JSON so non-developers can extend it

## License

MIT — see [LICENSE](LICENSE).
