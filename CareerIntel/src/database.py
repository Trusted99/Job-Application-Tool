
import sqlite3
from pathlib import Path

# Project root directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Database location
DATABASE_DIR = BASE_DIR / "data" / "database"
DATABASE_PATH = DATABASE_DIR / "careerintel.db"


def get_connection():
    """Create and return a SQLite database connection."""

    DATABASE_DIR.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


def initialize_database():
    """Create all required database tables."""

    connection = get_connection()

    try:
        cursor = connection.cursor()

        # LinkedIn profiles
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                profile_url TEXT NOT NULL UNIQUE,
                profile_name TEXT,
                profile_type TEXT DEFAULT 'person',
                organization TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Career keyword library
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS keywords (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                keyword TEXT NOT NULL UNIQUE,
                category TEXT,
                source TEXT DEFAULT 'initial',
                status TEXT DEFAULT 'active',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Search history
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS search_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                profile_id INTEGER,
                search_query TEXT NOT NULL,
                provider TEXT,
                results_count INTEGER DEFAULT 0,
                search_status TEXT DEFAULT 'pending',
                searched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (profile_id) REFERENCES profiles(id)
                    ON DELETE SET NULL
            )
        """)

        # Collected posts
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                post_url TEXT NOT NULL UNIQUE,
                author_name TEXT,
                author_profile_url TEXT,
                post_text TEXT,
                published_at TEXT,
                topic TEXT,
                source TEXT,
                relevance_score REAL DEFAULT 0,
                collected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Relationship between posts and keywords
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS post_keywords (
                post_id INTEGER NOT NULL,
                keyword_id INTEGER NOT NULL,
                PRIMARY KEY (post_id, keyword_id),
                FOREIGN KEY (post_id) REFERENCES posts(id)
                    ON DELETE CASCADE,
                FOREIGN KEY (keyword_id) REFERENCES keywords(id)
                    ON DELETE CASCADE
            )
        """)

        connection.commit()

    finally:
        connection.close()


def get_database_stats():
    """Return basic database record counts."""

    connection = get_connection()

    try:
        cursor = connection.cursor()

        tables = ["profiles", "keywords", "search_history", "posts"]

        stats = {}

        for table in tables:
            cursor.execute(f"SELECT COUNT(*) FROM {table}")
            stats[table] = cursor.fetchone()[0]

        return stats

    finally:
        connection.close()
