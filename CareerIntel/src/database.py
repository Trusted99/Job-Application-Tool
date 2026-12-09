import sqlite3
from pathlib import Path

# Project root: CareerIntel/src/database.py -> CareerIntel/
BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_DIR = BASE_DIR / "data" / "database"
DATABASE_PATH = DATABASE_DIR / "careerintel.db"
SCHEMA_VERSION = 2


def get_connection():
    """Create a SQLite connection with foreign-key enforcement enabled."""
    DATABASE_DIR.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    connection.execute("PRAGMA busy_timeout = 5000")
    return connection


def _table_columns(cursor, table_name):
    cursor.execute(f"PRAGMA table_info({table_name})")
    return {row["name"] for row in cursor.fetchall()}


def _ensure_columns(cursor, table_name, columns):
    """Add missing columns without changing existing columns or records."""
    existing = _table_columns(cursor, table_name)
    for name, definition in columns.items():
        if name not in existing:
            cursor.execute(
                f"ALTER TABLE {table_name} ADD COLUMN {name} {definition}"
            )


def _create_core_tables(cursor):
    """Create the original CareerIntel tables if they do not exist."""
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
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS search_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            profile_id INTEGER,
            search_query TEXT NOT NULL,
            provider TEXT,
            results_count INTEGER DEFAULT 0,
            search_status TEXT DEFAULT 'pending',
            searched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (profile_id) REFERENCES profiles(id) ON DELETE SET NULL
        )
    """)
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
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS post_keywords (
            post_id INTEGER NOT NULL,
            keyword_id INTEGER NOT NULL,
            PRIMARY KEY (post_id, keyword_id),
            FOREIGN KEY (post_id) REFERENCES posts(id) ON DELETE CASCADE,
            FOREIGN KEY (keyword_id) REFERENCES keywords(id) ON DELETE CASCADE
        )
    """)


def _create_search_tables(cursor):
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS search_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            profile_id INTEGER,
            profile_url TEXT,
            target_author_name TEXT,
            discovery_scope TEXT DEFAULT 'both',
            search_depth TEXT DEFAULT 'deep',
            run_status TEXT DEFAULT 'pending',
            queries_planned INTEGER DEFAULT 0,
            queries_executed INTEGER DEFAULT 0,
            results_found INTEGER DEFAULT 0,
            results_saved INTEGER DEFAULT 0,
            started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            completed_at TIMESTAMP,
            error_message TEXT,
            FOREIGN KEY (profile_id) REFERENCES profiles(id) ON DELETE SET NULL
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS search_queries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            search_run_id INTEGER NOT NULL,
            query_text TEXT NOT NULL,
            discovery_type TEXT NOT NULL,
            keyword_id INTEGER,
            provider TEXT,
            results_count INTEGER DEFAULT 0,
            query_status TEXT DEFAULT 'pending',
            searched_at TIMESTAMP,
            error_message TEXT,
            FOREIGN KEY (search_run_id) REFERENCES search_runs(id) ON DELETE CASCADE,
            FOREIGN KEY (keyword_id) REFERENCES keywords(id) ON DELETE SET NULL
        )
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_search_history_profile
        ON search_history(profile_id)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_search_queries_run
        ON search_queries(search_run_id)
    """)


def _create_contributor_tables(cursor):
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS contributors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            contributor_name TEXT NOT NULL,
            profile_url TEXT UNIQUE,
            headline TEXT,
            organization TEXT,
            contributor_type TEXT DEFAULT 'unknown',
            role_verification_status TEXT DEFAULT 'unverified',
            role_evidence TEXT,
            first_seen_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_seen_at TIMESTAMP,
            total_comments INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP
        )
    """)


def _create_comment_tables(cursor):
    """Comments and nested replies share one table via parent_comment_id."""
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER NOT NULL,
            contributor_id INTEGER,
            external_comment_id TEXT,
            comment_url TEXT,
            author_name TEXT,
            author_profile_url TEXT,
            comment_text TEXT,
            parent_comment_id INTEGER,
            published_at TEXT,
            is_creator_reply INTEGER DEFAULT 0,
            relevance_score REAL DEFAULT 0,
            comment_category TEXT DEFAULT 'unclassified',
            verification_status TEXT DEFAULT 'unverified',
            source_provider TEXT,
            content_status TEXT DEFAULT 'available',
            collected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP,
            FOREIGN KEY (post_id) REFERENCES posts(id) ON DELETE CASCADE,
            FOREIGN KEY (contributor_id) REFERENCES contributors(id) ON DELETE SET NULL,
            FOREIGN KEY (parent_comment_id) REFERENCES comments(id) ON DELETE CASCADE,
            UNIQUE(post_id, external_comment_id)
        )
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_comments_post ON comments(post_id)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_comments_parent ON comments(parent_comment_id)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_comments_contributor ON comments(contributor_id)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_comments_relevance ON comments(relevance_score)
    """)


def _create_analysis_tables(cursor):
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS post_analysis (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER NOT NULL,
            analysis_version TEXT,
            model_provider TEXT,
            model_name TEXT,
            main_topic TEXT,
            problem_addressed TEXT,
            key_lessons TEXT,
            actionable_recommendations TEXT,
            target_audience TEXT,
            strategy_type TEXT,
            evidence TEXT,
            analysis_status TEXT DEFAULT 'completed',
            analyzed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (post_id) REFERENCES posts(id) ON DELETE CASCADE
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS comment_analysis (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            comment_id INTEGER NOT NULL,
            analysis_version TEXT,
            model_provider TEXT,
            model_name TEXT,
            main_argument TEXT,
            practical_lesson TEXT,
            experience_shared TEXT,
            topic TEXT,
            relationship_to_post TEXT,
            evidence TEXT,
            actionable_value REAL DEFAULT 0,
            analysis_status TEXT DEFAULT 'completed',
            analyzed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (comment_id) REFERENCES comments(id) ON DELETE CASCADE
        )
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_post_analysis_post ON post_analysis(post_id)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_comment_analysis_comment
        ON comment_analysis(comment_id)
    """)


def _create_discussion_tables(cursor):
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS post_comment_stats (
            post_id INTEGER PRIMARY KEY,
            total_comments INTEGER DEFAULT 0,
            relevant_comments INTEGER DEFAULT 0,
            actionable_comments INTEGER DEFAULT 0,
            distinct_contributors INTEGER DEFAULT 0,
            verified_expert_contributions INTEGER DEFAULT 0,
            creator_replies INTEGER DEFAULT 0,
            alternative_perspectives INTEGER DEFAULT 0,
            knowledge_density REAL DEFAULT 0,
            last_calculated_at TIMESTAMP,
            FOREIGN KEY (post_id) REFERENCES posts(id) ON DELETE CASCADE
        )
    """)


def _create_collective_report_tables(cursor):
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS collective_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            report_title TEXT NOT NULL,
            topic TEXT,
            report_scope TEXT,
            model_provider TEXT,
            model_name TEXT,
            methodology TEXT,
            recurring_patterns TEXT,
            common_strategies TEXT,
            contradictions TEXT,
            actionable_recommendations TEXT,
            evidence_summary TEXT,
            posts_analyzed INTEGER DEFAULT 0,
            report_status TEXT DEFAULT 'completed',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS collective_report_posts (
            report_id INTEGER NOT NULL,
            post_id INTEGER NOT NULL,
            PRIMARY KEY (report_id, post_id),
            FOREIGN KEY (report_id) REFERENCES collective_reports(id) ON DELETE CASCADE,
            FOREIGN KEY (post_id) REFERENCES posts(id) ON DELETE CASCADE
        )
    """)


def _create_indexes(cursor):
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_posts_author_url
        ON posts(author_profile_url)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_posts_published_at ON posts(published_at)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_posts_discovery_type ON posts(discovery_type)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_post_keywords_keyword
        ON post_keywords(keyword_id)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_contributors_profile_url
        ON contributors(profile_url)
    """)


def initialize_database():
    """
    Initialize CareerIntel and apply additive, repeatable schema migrations.
    Existing profiles, keywords, search history, posts and relationships remain.
    """
    connection = get_connection()
    try:
        cursor = connection.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS schema_version (
                version INTEGER PRIMARY KEY,
                applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        _create_core_tables(cursor)

        # Additive changes to existing tables.
        _ensure_columns(cursor, "search_history", {
            "search_run_id": "INTEGER",
            "discovery_type": "TEXT",
            "search_depth": "TEXT",
            "error_message": "TEXT"
        })
        _ensure_columns(cursor, "posts", {
            "post_title": "TEXT",
            "snippet": "TEXT",
            "discovery_type": "TEXT",
            "verification_status": "TEXT DEFAULT 'unverified'",
            "content_status": "TEXT DEFAULT 'not_retrieved'",
            "content_retrieved_at": "TIMESTAMP",
            "source_provider": "TEXT",
            "engagement_data": "TEXT",
            "last_seen_at": "TIMESTAMP",
            "updated_at": "TIMESTAMP"
        })

        _create_search_tables(cursor)
        _create_contributor_tables(cursor)
        _create_comment_tables(cursor)
        _create_analysis_tables(cursor)
        _create_discussion_tables(cursor)
        _create_collective_report_tables(cursor)
        _create_indexes(cursor)

        cursor.execute(
            "INSERT OR IGNORE INTO schema_version (version) VALUES (?)",
            (SCHEMA_VERSION,)
        )
        connection.commit()

    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def get_database_stats():
    """Return record counts for original and Phase 2 tables."""
    tables = [
        "profiles",
        "keywords",
        "search_history",
        "posts",
        "post_keywords",
        "search_runs",
        "search_queries",
        "contributors",
        "comments",
        "post_analysis",
        "comment_analysis",
        "post_comment_stats",
        "collective_reports",
        "collective_report_posts"
    ]

    connection = get_connection()
    try:
        cursor = connection.cursor()
        stats = {}
        for table in tables:
            cursor.execute(f"SELECT COUNT(*) FROM {table}")
            stats[table] = cursor.fetchone()[0]

        cursor.execute("SELECT MAX(version) FROM schema_version")
        version = cursor.fetchone()[0]
        stats["schema_version"] = version or 0
        return stats
    finally:
        connection.close()


def backup_database(destination=None):
    """Create a consistent SQLite backup and return its path."""
    from datetime import datetime

    if not DATABASE_PATH.exists():
        raise FileNotFoundError(
            "CareerIntel database does not exist. Initialize it first."
        )

    if destination is None:
        backup_dir = BASE_DIR / "data" / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        destination = backup_dir / f"careerintel_{timestamp}.db"
    else:
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)

    source = get_connection()
    target = sqlite3.connect(destination)
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()

    return destination
