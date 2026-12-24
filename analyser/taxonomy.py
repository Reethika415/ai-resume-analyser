"""Skill taxonomy used for extraction.

Each canonical skill maps to a category and a tuple of aliases.  Aliases are
matched case-insensitively on word boundaries, so ``JS`` matches "JS" but not
the inside of another word.  Keeping this data in one module makes the
taxonomy easy to extend and easy to explain: extraction is deterministic and
auditable, not a black box.
"""

from __future__ import annotations

# category -> {canonical skill: (aliases...)}
TAXONOMY: dict[str, dict[str, tuple[str, ...]]] = {
    "Languages": {
        "Python": ("python",),
        "Java": ("java",),
        "C++": ("c++", "cpp"),
        "C": ("c programming", "c language"),
        "C#": ("c#", "csharp"),
        "JavaScript": ("javascript", "js", "ecmascript"),
        "TypeScript": ("typescript", "ts"),
        "Go": ("golang", "go language"),
        "Rust": ("rust",),
        "Kotlin": ("kotlin",),
        "Swift": ("swift",),
        "PHP": ("php",),
        "Ruby": ("ruby",),
        "SQL": ("sql",),
        "HTML": ("html", "html5"),
        "CSS": ("css", "css3"),
    },
    "Backend": {
        "FastAPI": ("fastapi",),
        "Flask": ("flask",),
        "Django": ("django",),
        "Node.js": ("node.js", "nodejs", "node"),
        "Express": ("express.js", "expressjs", "express"),
        "Spring Boot": ("spring boot", "springboot", "spring"),
        ".NET": (".net", "dotnet", "asp.net"),
        "REST APIs": ("rest api", "rest apis", "restful", "api development"),
        "GraphQL": ("graphql",),
        "Microservices": ("microservices", "microservice"),
    },
    "Frontend": {
        "React": ("react", "react.js", "reactjs"),
        "Angular": ("angular",),
        "Vue.js": ("vue.js", "vuejs", "vue"),
        "Next.js": ("next.js", "nextjs"),
        "Tailwind CSS": ("tailwind css", "tailwind"),
        "Bootstrap": ("bootstrap",),
        "Redux": ("redux",),
    },
    "Databases": {
        "MySQL": ("mysql",),
        "PostgreSQL": ("postgresql", "postgres"),
        "MongoDB": ("mongodb", "mongo db", "mongo"),
        "Redis": ("redis",),
        "SQLite": ("sqlite",),
        "Firebase": ("firebase", "firestore"),
        "DynamoDB": ("dynamodb",),
        "Elasticsearch": ("elasticsearch",),
        "Vector Search": ("vector search", "vector database", "embeddings search"),
    },
    "Cloud & DevOps": {
        "AWS": ("aws", "amazon web services"),
        "Azure": ("azure", "microsoft azure"),
        "Google Cloud": ("google cloud", "gcp", "google cloud platform"),
        "Docker": ("docker", "containers", "containerisation", "containerization"),
        "Kubernetes": ("kubernetes", "k8s"),
        "CI/CD": ("ci/cd", "continuous integration", "continuous delivery"),
        "GitHub Actions": ("github actions",),
        "Jenkins": ("jenkins",),
        "Terraform": ("terraform",),
        "Linux": ("linux", "unix"),
        "Nginx": ("nginx",),
    },
    "ML & AI": {
        "Machine Learning": ("machine learning", "ml models", "ml model"),
        "Deep Learning": ("deep learning", "neural networks", "neural network"),
        "Natural Language Processing": (
            "natural language processing",
            "nlp",
            "text classification",
        ),
        "Computer Vision": ("computer vision", "image classification", "opencv"),
        "Generative AI": ("generative ai", "genai", "gen ai", "llm", "llms"),
        "RAG": ("rag", "retrieval-augmented generation", "retrieval augmented generation"),
        "scikit-learn": ("scikit-learn", "sklearn"),
        "TensorFlow": ("tensorflow",),
        "PyTorch": ("pytorch",),
        "Pandas": ("pandas",),
        "NumPy": ("numpy",),
        "Data Analysis": ("data analysis", "data analytics", "exploratory data analysis"),
        "Prompt Engineering": ("prompt engineering",),
    },
    "Tools & Practices": {
        "Git": ("git",),
        "GitHub": ("github",),
        "Data Structures": ("data structures", "dsa"),
        "Algorithms": ("algorithms", "algorithm design"),
        "Object-Oriented Programming": (
            "object-oriented programming",
            "object oriented programming",
            "oop",
        ),
        "Unit Testing": ("unit testing", "unit tests", "pytest", "unittest", "junit"),
        "Agile": ("agile", "scrum"),
        "System Design": ("system design",),
        "DBMS": ("dbms", "database management", "relational database"),
        "Operating Systems": ("operating systems", "operating system"),
        "Computer Networks": ("computer networks", "computer network", "networking"),
        "VS Code": ("vs code", "visual studio code"),
        "Postman": ("postman",),
        "Figma": ("figma",),
    },
}


def all_skills() -> list[str]:
    """Return every canonical skill name in the taxonomy."""
    return [skill for skills in TAXONOMY.values() for skill in skills]


def skill_category(skill: str) -> str:
    """Return the category of a canonical skill, or ``"Other"``."""
    for category, skills in TAXONOMY.items():
        if skill in skills:
            return category
    return "Other"
