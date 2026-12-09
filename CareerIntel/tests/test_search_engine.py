
"""
CareerIntel Search Engine Tests
--------------------------------

Tests:
1. Search run creation.
2. Post metadata storage.
3. Keyword association.
4. Duplicate post detection.
5. Profile discovery priority.
6. Database connection remains available for assertions.
"""

import sqlite3
import unittest

from unittest.mock import patch

from src.services.search_engine import run_profile_search

from src.services.search_provider import (
    SearchResponse,
    SearchResult,
)


# =====================================================
# TEST DATABASE CONNECTION WRAPPER
# =====================================================

class NonClosingConnection:
    """
    Keeps the shared in-memory SQLite connection alive
    when the search engine calls connection.close().
    """

    def __init__(self, connection):
        self.connection = connection

    def close(self):
        # Intentionally do not close the test database.
        pass

    def __getattr__(self, name):
        return getattr(self.connection, name)


# =====================================================
# FAKE SEARCH PROVIDER
# =====================================================

class FakeProvider:

    provider_name = "fake_provider"

    def __init__(self):
        self.calls = []

    def search(
        self,
        query,
        *,
        page=0,
        num_results=10,
    ):

        self.calls.append(
            (query, page, num_results)
        )

        return SearchResponse(
            provider=self.provider_name,
            query=query,

            results=[
                SearchResult(
                    title="Practical job search advice",
                    url=(
                        "https://www.linkedin.com/"
                        "posts/example-post"
                    ),
                    snippet=(
                        "A short indexed result snippet."
                    ),
                )
            ] if page == 0 else [],

            page=page,
            has_more=False,
        )


# =====================================================
# SEARCH ENGINE TESTS
# =====================================================

class TestSearchEngine(unittest.TestCase):

    def setUp(self):

        # Create an in-memory database.
        self.db = sqlite3.connect(":memory:")

        self.db.row_factory = sqlite3.Row

        self.db.execute(
            "PRAGMA foreign_keys = ON"
        )

        # -------------------------------------------------
        # Create required test tables.
        # -------------------------------------------------

        self.db.executescript("""

            CREATE TABLE profiles (
                id INTEGER PRIMARY KEY,
                profile_url TEXT,
                profile_name TEXT
            );

            CREATE TABLE keywords (
                id INTEGER PRIMARY KEY,
                keyword TEXT UNIQUE,
                category TEXT
            );

            CREATE TABLE search_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                profile_id INTEGER,
                profile_url TEXT,
                target_author_name TEXT,
                discovery_scope TEXT,
                search_depth TEXT,
                run_status TEXT,
                queries_planned INTEGER,
                queries_executed INTEGER DEFAULT 0,
                results_found INTEGER DEFAULT 0,
                results_saved INTEGER DEFAULT 0,
                started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                completed_at TIMESTAMP,
                error_message TEXT
            );

            CREATE TABLE search_queries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                search_run_id INTEGER,
                query_text TEXT,
                discovery_type TEXT,
                keyword_id INTEGER,
                provider TEXT,
                results_count INTEGER DEFAULT 0,
                query_status TEXT,
                searched_at TIMESTAMP,
                error_message TEXT
            );

            CREATE TABLE posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                post_url TEXT UNIQUE,
                author_name TEXT,
                author_profile_url TEXT,
                post_text TEXT,
                published_at TEXT,
                topic TEXT,
                source TEXT,
                relevance_score REAL DEFAULT 0,
                collected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                post_title TEXT,
                snippet TEXT,
                discovery_type TEXT,
                verification_status TEXT,
                content_status TEXT,
                content_retrieved_at TIMESTAMP,
                source_provider TEXT,
                engagement_data TEXT,
                last_seen_at TIMESTAMP,
                updated_at TIMESTAMP
            );

            CREATE TABLE post_keywords (
                post_id INTEGER,
                keyword_id INTEGER,
                PRIMARY KEY (post_id, keyword_id)
            );

            CREATE TABLE search_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                profile_id INTEGER,
                search_query TEXT,
                provider TEXT,
                results_count INTEGER,
                search_status TEXT,
                searched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                search_run_id INTEGER,
                discovery_type TEXT,
                search_depth TEXT,
                error_message TEXT
            );

        """)

        # -------------------------------------------------
        # Insert sample profile.
        # -------------------------------------------------

        self.db.execute(
            """
            INSERT INTO profiles (
                id,
                profile_url,
                profile_name
            )
            VALUES (?, ?, ?)
            """,
            (
                1,
                "https://www.linkedin.com/in/sample-person/",
                "Sample Person",
            ),
        )

        # -------------------------------------------------
        # Insert sample keyword.
        # -------------------------------------------------

        self.db.execute(
            """
            INSERT INTO keywords (
                id,
                keyword,
                category
            )
            VALUES (?, ?, ?)
            """,
            (
                1,
                "job search strategy",
                "job_search_strategies",
            ),
        )

        self.db.commit()

        # -------------------------------------------------
        # Sample profile dictionary.
        # -------------------------------------------------

        self.profile = {
            "id": 1,
            "profile_url": (
                "https://www.linkedin.com/in/sample-person/"
            ),
            "profile_name": "Sample Person",
        }

        # Initialize fake provider.
        self.fake_provider = FakeProvider()

    def tearDown(self):

        # Close the real database after each test.
        if self.db:
            self.db.close()

    # =================================================
    # TEST 1: SEARCH RUN AND POST STORAGE
    # =================================================

    def test_saves_search_run_and_post_metadata(self):

        def fake_connection():
            return NonClosingConnection(self.db)

        generated_queries = [

            {
                "query": (
                    'site:linkedin.com/posts/ '
                    '"Sample Person" '
                    '"job search strategy"'
                ),

                "keyword": "job search strategy",

                "category": "job_search_strategies",

                "strategy": "profile_specific",

                "priority": 20,

                "profile_url": self.profile["profile_url"],
            }

        ]

        with patch(
            "src.services.search_engine.generate_queries",
            return_value=generated_queries,
        ), patch(
            "src.services.search_engine.get_connection",
            side_effect=fake_connection,
        ):

            result = run_profile_search(
                self.profile,
                provider=self.fake_provider,
                query_limit=1,
            )

        # Verify search run.
        self.assertEqual(
            result["status"],
            "completed",
        )

        # Verify new post count.
        self.assertEqual(
            result["new_posts_saved"],
            1,
        )

        # Verify executed queries.
        self.assertEqual(
            result["queries_executed"],
            1,
        )

        # Verify post metadata.
        post = self.db.execute(
            """
            SELECT *
            FROM posts
            """
        ).fetchone()

        self.assertEqual(
            post["post_title"],
            "Practical job search advice",
        )

        self.assertEqual(
            post["snippet"],
            "A short indexed result snippet.",
        )

        self.assertEqual(
            post["discovery_type"],
            "profile",
        )

        self.assertEqual(
            post["content_status"],
            "not_retrieved",
        )

        # Verify keyword association.
        keyword_count = self.db.execute(
            """
            SELECT COUNT(*)
            FROM post_keywords
            """
        ).fetchone()[0]

        self.assertEqual(
            keyword_count,
            1,
        )

        # Verify search history.
        history_count = self.db.execute(
            """
            SELECT COUNT(*)
            FROM search_history
            """
        ).fetchone()[0]

        self.assertEqual(
            history_count,
            1,
        )

        # Verify search run record.
        run_count = self.db.execute(
            """
            SELECT COUNT(*)
            FROM search_runs
            """
        ).fetchone()[0]

        self.assertEqual(
            run_count,
            1,
        )

    # =================================================
    # TEST 2: DUPLICATE POST DETECTION
    # =================================================

    def test_deduplicates_same_post_across_queries(self):

        def fake_connection():
            return NonClosingConnection(self.db)

        generated_queries = [

            {
                "query": "query one",

                "keyword": "job search strategy",

                "category": "job_search_strategies",

                "strategy": "broad_discovery",

                "priority": 17,

                "profile_url": self.profile["profile_url"],
            },

            {
                "query": "query two",

                "keyword": "job search strategy",

                "category": "job_search_strategies",

                "strategy": "profile_specific",

                "priority": 20,

                "profile_url": self.profile["profile_url"],
            }

        ]

        with patch(
            "src.services.search_engine.generate_queries",
            return_value=generated_queries,
        ), patch(
            "src.services.search_engine.get_connection",
            side_effect=fake_connection,
        ):

            result = run_profile_search(
                self.profile,
                provider=self.fake_provider,
                query_limit=2,
            )

        # Both queries discover the same URL.
        # Only one post should be stored.

        post_count = self.db.execute(
            """
            SELECT COUNT(*)
            FROM posts
            """
        ).fetchone()[0]

        self.assertEqual(
            post_count,
            1,
        )

        self.assertEqual(
            result["new_posts_saved"],
            1,
        )

        self.assertEqual(
            result["duplicate_results"],
            1,
        )

        # Profile-specific discovery should take priority.
        post = self.db.execute(
            """
            SELECT discovery_type
            FROM posts
            """
        ).fetchone()

        self.assertEqual(
            post["discovery_type"],
            "profile",
        )

        # Both queries should be recorded.
        history_count = self.db.execute(
            """
            SELECT COUNT(*)
            FROM search_history
            """
        ).fetchone()[0]

        self.assertEqual(
            history_count,
            2,
        )

    # =================================================
    # TEST 3: INVALID PROFILE
    # =================================================

    def test_rejects_profile_without_database_id(self):

        invalid_profile = {
            "profile_url": (
                "https://www.linkedin.com/in/sample-person/"
            )
        }

        with self.assertRaises(ValueError):

            run_profile_search(
                invalid_profile,
                provider=self.fake_provider,
            )

    # =================================================
    # TEST 4: INVALID QUERY LIMIT
    # =================================================

    def test_rejects_invalid_query_limit(self):

        with self.assertRaises(ValueError):

            run_profile_search(
                self.profile,
                provider=self.fake_provider,
                query_limit=0,
            )

    # =================================================
    # TEST 5: INVALID PAGINATION
    # =================================================

    def test_rejects_invalid_pages_per_query(self):

        with self.assertRaises(ValueError):

            run_profile_search(
                self.profile,
                provider=self.fake_provider,
                pages_per_query=0,
            )


# =====================================================
# RUN TESTS
# =====================================================

if __name__ == "__main__":

    unittest.main()
