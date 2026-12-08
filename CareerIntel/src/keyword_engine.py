
import json
from pathlib import Path

from src.database import get_connection


BASE_DIR = Path(__file__).resolve().parent.parent

KEYWORD_FILE = (
    BASE_DIR / "data" / "keywords" / "career_keywords.json"
)


def load_keyword_library():
    """Load the initial keyword library from JSON."""

    if not KEYWORD_FILE.exists():
        raise FileNotFoundError(
            f"Keyword library not found: {KEYWORD_FILE}"
        )

    with open(KEYWORD_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def add_keyword(keyword, category, source="manual"):
    """Add a keyword while preventing duplicates."""

    keyword = keyword.strip()
    category = category.strip().lower()

    if not keyword:
        raise ValueError("Keyword cannot be empty.")

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT id FROM keywords
            WHERE LOWER(keyword) = LOWER(?)
        """, (keyword,))

        existing = cursor.fetchone()

        if existing:
            return False

        cursor.execute("""
            INSERT INTO keywords (
                keyword,
                category,
                source,
                status
            )
            VALUES (?, ?, ?, 'active')
        """, (keyword, category, source))

        connection.commit()

        return True

    finally:
        connection.close()


def seed_keywords():
    """Import the predefined keyword library into SQLite."""

    library = load_keyword_library()

    added = 0
    skipped = 0

    for category, keyword_list in library.items():

        for keyword in keyword_list:

            if add_keyword(
                keyword=keyword,
                category=category,
                source="initial"
            ):
                added += 1
            else:
                skipped += 1

    return {
        "added": added,
        "skipped": skipped,
        "categories": len(library)
    }


def get_keywords(category=None, active_only=True):
    """Retrieve keywords, optionally filtered by category."""

    connection = get_connection()

    try:
        cursor = connection.cursor()

        query = "SELECT * FROM keywords WHERE 1=1"
        parameters = []

        if category:
            query += " AND LOWER(category) = LOWER(?)"
            parameters.append(category)

        if active_only:
            query += " AND status = 'active'"

        query += " ORDER BY category, keyword"

        cursor.execute(query, parameters)

        return [dict(row) for row in cursor.fetchall()]

    finally:
        connection.close()


def get_keyword_categories():
    """Return all keyword categories."""

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT category, COUNT(*) AS keyword_count
            FROM keywords
            WHERE status = 'active'
            GROUP BY category
            ORDER BY category
        """)

        return [dict(row) for row in cursor.fetchall()]

    finally:
        connection.close()


def deactivate_keyword(keyword_id):
    """Deactivate a keyword without deleting its record."""

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            UPDATE keywords
            SET status = 'inactive'
            WHERE id = ?
        """, (keyword_id,))

        connection.commit()

        return cursor.rowcount > 0

    finally:
        connection.close()


def get_keyword_stats():
    """Return keyword library statistics."""

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT COUNT(*) FROM keywords
            WHERE status = 'active'
        """)

        active = cursor.fetchone()[0]

        cursor.execute("""
            SELECT COUNT(*) FROM keywords
            WHERE source = 'ai_discovered'
        """)

        ai_discovered = cursor.fetchone()[0]

        cursor.execute("""
            SELECT COUNT(DISTINCT category)
            FROM keywords
            WHERE status = 'active'
        """)

        categories = cursor.fetchone()[0]

        return {
            "active_keywords": active,
            "ai_discovered": ai_discovered,
            "categories": categories
        }

    finally:
        connection.close()
