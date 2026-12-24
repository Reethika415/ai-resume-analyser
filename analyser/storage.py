"""Optional MongoDB Atlas persistence.

This module is a no-op unless BOTH conditions hold:

* the ``MONGODB_URI`` environment variable is set, and
* the optional ``pymongo`` package is installed.

That keeps the core project dependency-free while still demonstrating how
results would be stored in a real deployment (for example, tracking how a
resume's score improves across versions).
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any


def save_analysis(report: dict[str, Any]) -> bool:
    """Save one analysis report to MongoDB if configured.

    Returns ``True`` when a document was inserted, ``False`` when storage is
    not configured.  Connection errors are allowed to propagate so a
    misconfigured deployment fails loudly instead of silently losing data.
    """
    uri = os.environ.get("MONGODB_URI")
    if not uri:
        return False
    try:
        from pymongo import MongoClient  # type: ignore[import-not-found]
    except ImportError:
        return False

    document = dict(report)
    document["created_at"] = datetime.now(timezone.utc)
    client = MongoClient(uri, serverSelectionTimeoutMS=5000)
    try:
        client["ai_resume_analyser"]["analyses"].insert_one(document)
    finally:
        client.close()
    return True
