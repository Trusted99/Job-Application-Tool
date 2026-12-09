
"""
CareerIntel Search Engine
-------------------------

Connects:
1. Existing query_builder.py
2. Search provider (SerpApi)
3. Search run tracking
4. Post metadata collection
5. Keyword association
6. Duplicate detection
7. Search history

IMPORTANT:
This module collects publicly indexed search-result metadata.
It does not claim to retrieve complete LinkedIn post histories
or private comments.
"""

from __future__ import annotations

from typing import Any, Optional

from src.database import get_connection
from src.query_builder import generate_queries

from src.services.search_provider import (
    SearchProvider,
    get_search_provider,
)


class SearchEngineError(RuntimeError):
    """Raised when a search operation fails."""


def _discovery_type(strategy: str) -> str:
    """Convert query strategy into database discovery type."""

    if strategy == "profile_specific":
        return "profile"

    return "topic"


def _save_result(
    cursor,
    result,
    query_item: dict,
    provider_name: str,
) -> tuple[int, bool]:
    """
    Save a search result into the database.

    Returns:
        post_id
        inserted_new_post
    """

    cursor.execute(
        """
        INSERT OR IGNORE INTO posts (
            post_url,
            post_title,
            snippet,
            source,
            source_provider,
            discovery_type,
            verification_status,
            content_status,
            last_seen_at,
            updated_at
        )
        VALUES (
            ?, ?, ?, ?, ?, ?,
            'unverified',
            'not_retrieved',
            CURRENT_TIMESTAMP,
            CURRENT_TIMESTAMP
        )
        """,
        (
            result.url,
            result.title,
            result.snippet,
            provider_name,
            provider_name,
            _discovery_type(query_item["strategy"]),
        ),
    )

    inserted = cursor.rowcount == 1

    # Retrieve post ID.
    cursor.execute(
        """
        SELECT id
        FROM posts
        WHERE post_url = ?
        """,
        (result.url,),
    )

    row = cursor.fetchone()

    if row is None:
        raise SearchEngineError(
            f"Could not retrieve saved post: {result.url}"
        )

    post_id = (
        row["id"]
        if hasattr(row, "keys")
        else row[0]
    )

    # Associate discovered post with its keyword.
    cursor.execute(
        """
        SELECT id
        FROM keywords
        WHERE keyword = ?
        """,
        (query_item["keyword"],),
    )

    keyword_row = cursor.fetchone()

    if keyword_row is not None:

        keyword_id = (
            keyword_row["id"]
            if hasattr(keyword_row, "keys")
            else keyword_row[0]
        )

        cursor.execute(
            """
            INSERT OR IGNORE INTO post_keywords (
                post_id,
                keyword_id
            )
            VALUES (?, ?)
            """,
            (post_id, keyword_id),
        )

    # Preserve profile-specific discovery classification.
    if _discovery_type(query_item["strategy"]) == "profile":

        cursor.execute(
            """
            UPDATE posts
            SET discovery_type = 'profile',
                last_seen_at = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (post_id,),
        )

    else:

        cursor.execute(
            """
            UPDATE posts
            SET last_seen_at = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (post_id,),
        )

    return post_id, inserted


def run_profile_search(
    profile: dict[str, Any],
    *,
    provider: Optional[SearchProvider] = None,
    provider_name: Optional[str] = None,
    query_limit: int = 10,
    pages_per_query: int = 1,
    results_per_page: int = 10,
    category: Optional[str] = None,
    discovery_scope: str = "both",
) -> dict[str, Any]:
    """
    Execute a complete search run for a saved LinkedIn profile.

    Parameters:
        profile:
            Profile dictionary from the existing profile manager.

        provider:
            Optional search provider instance.

        provider_name:
            Provider selection, defaults to configured provider.

        query_limit:
            Maximum generated queries to execute.

        pages_per_query:
            Maximum pages to retrieve per query.

        results_per_page:
            Number of results requested per page.

        category:
            Optional keyword category filter.

        discovery_scope:
            Currently supports both profile and topic discovery.

    Returns:
        Dictionary containing search statistics.
    """

    # -------------------------------------------------
    # 1. Validate inputs
    # -------------------------------------------------

    if not isinstance(profile, dict):
        raise TypeError(
            "Profile must be a dictionary."
        )

    if not profile.get("id"):
        raise ValueError(
            "Profile must contain a saved database ID."
        )

    if not profile.get("profile_url"):
        raise ValueError(
            "Profile must contain profile_url."
        )

    if discovery_scope != "both":
        raise ValueError(
            "Currently supported discovery_scope: both"
        )

    if query_limit < 1:
        raise ValueError(
            "query_limit must be at least 1."
        )

    if pages_per_query < 1:
        raise ValueError(
            "pages_per_query must be at least 1."
        )

    if not 1 <= results_per_page <= 100:
        raise ValueError(
            "results_per_page must be between 1 and 100."
        )

    # -------------------------------------------------
    # 2. Generate queries using existing query builder
    # -------------------------------------------------

    generated_queries = generate_queries(
        profile=profile,
        limit=query_limit,
        category=category,
    )

    if not generated_queries:
        raise SearchEngineError(
            "No queries generated. Check your keyword library."
        )

    # -------------------------------------------------
    # 3. Initialize provider
    # -------------------------------------------------

    active_provider = (
        provider
        if provider is not None
        else get_search_provider(provider_name)
    )

    provider_label = getattr(
        active_provider,
        "provider_name",
        provider_name or "custom",
    )

    # -------------------------------------------------
    # 4. Initialize database
    # -------------------------------------------------

    connection = get_connection()

    run_id = None

    queries_executed = 0
    results_found = 0
    results_saved = 0
    duplicate_results = 0

    errors = []

    try:

        cursor = connection.cursor()

        # -------------------------------------------------
        # 5. Create search run
        # -------------------------------------------------

        cursor.execute(
            """
            INSERT INTO search_runs (
                profile_id,
                profile_url,
                target_author_name,
                discovery_scope,
                search_depth,
                run_status,
                queries_planned
            )
            VALUES (
                ?, ?, ?, ?,
                'deep',
                'running',
                ?
            )
            """,
            (
                profile["id"],
                profile["profile_url"],
                profile.get("profile_name"),
                discovery_scope,
                len(generated_queries),
            ),
        )

        run_id = cursor.lastrowid

        connection.commit()

        # -------------------------------------------------
        # 6. Execute generated queries
        # -------------------------------------------------

        for query_item in generated_queries:

            query_text = query_item["query"]

            discovery_type = _discovery_type(
                query_item["strategy"]
            )

            # Record individual query.
            cursor.execute(
                """
                INSERT INTO search_queries (
                    search_run_id,
                    query_text,
                    discovery_type,
                    provider,
                    query_status
                )
                VALUES (?, ?, ?, ?, 'running')
                """,
                (
                    run_id,
                    query_text,
                    discovery_type,
                    provider_label,
                ),
            )

            query_id = cursor.lastrowid

            connection.commit()

            query_result_count = 0
            query_error = None

            try:

                # -------------------------------------------------
                # 7. Pagination
                # -------------------------------------------------

                for page in range(pages_per_query):

                    response = active_provider.search(
                        query_text,
                        page=page,
                        num_results=results_per_page,
                    )

                    queries_executed += 1

                    page_results = response.results

                    query_result_count += len(page_results)

                    results_found += len(page_results)

                    # -------------------------------------------------
                    # 8. Save discovered results
                    # -------------------------------------------------

                    for result in page_results:

                        if not result.url:
                            continue

                        _, inserted = _save_result(
                            cursor,
                            result,
                            query_item,
                            provider_label,
                        )

                        if inserted:

                            results_saved += 1

                        else:

                            duplicate_results += 1

                    connection.commit()

                    # Stop if there are no additional pages.
                    if not response.has_more:
                        break

                # Mark query as completed.
                cursor.execute(
                    """
                    UPDATE search_queries
                    SET results_count = ?,
                        query_status = 'completed',
                        searched_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (
                        query_result_count,
                        query_id,
                    ),
                )

            except Exception as error:

                connection.rollback()

                query_error = str(error)

                errors.append({
                    "query": query_text,
                    "error": query_error,
                })

                cursor.execute(
                    """
                    UPDATE search_queries
                    SET query_status = 'failed',
                        searched_at = CURRENT_TIMESTAMP,
                        error_message = ?
                    WHERE id = ?
                    """,
                    (
                        query_error[:1000],
                        query_id,
                    ),
                )

            # -------------------------------------------------
            # 9. Maintain existing search history
            # -------------------------------------------------

            cursor.execute(
                """
                INSERT INTO search_history (
                    profile_id,
                    search_query,
                    provider,
                    results_count,
                    search_status,
                    search_run_id,
                    discovery_type,
                    search_depth,
                    error_message
                )
                VALUES (
                    ?, ?, ?, ?, ?, ?, ?,
                    'deep',
                    ?
                )
                """,
                (
                    profile["id"],
                    query_text,
                    provider_label,
                    query_result_count,
                    (
                        "failed"
                        if query_error
                        else "completed"
                    ),
                    run_id,
                    discovery_type,
                    (
                        query_error[:1000]
                        if query_error
                        else None
                    ),
                ),
            )

            connection.commit()

        # -------------------------------------------------
        # 10. Finalize search run
        # -------------------------------------------------

        final_status = (
            "completed_with_errors"
            if errors
            else "completed"
        )

        cursor.execute(
            """
            UPDATE search_runs
            SET run_status = ?,
                queries_executed = ?,
                results_found = ?,
                results_saved = ?,
                completed_at = CURRENT_TIMESTAMP,
                error_message = ?
            WHERE id = ?
            """,
            (
                final_status,
                queries_executed,
                results_found,
                results_saved,
                (
                    f"{len(errors)} query error(s)"
                    if errors
                    else None
                ),
                run_id,
            ),
        )

        connection.commit()

        # -------------------------------------------------
        # 11. Return statistics
        # -------------------------------------------------

        return {
            "search_run_id": run_id,
            "profile_id": profile["id"],
            "profile_url": profile["profile_url"],
            "provider": provider_label,
            "queries_planned": len(generated_queries),
            "queries_executed": queries_executed,
            "results_found": results_found,
            "new_posts_saved": results_saved,
            "duplicate_results": duplicate_results,
            "errors": errors,
            "status": final_status,
        }

    except Exception as error:

        connection.rollback()

        if run_id is not None:

            try:

                connection.execute(
                    """
                    UPDATE search_runs
                    SET run_status = 'failed',
                        completed_at = CURRENT_TIMESTAMP,
                        error_message = ?
                    WHERE id = ?
                    """,
                    (str(error)[:1000], run_id),
                )

                connection.commit()

            except Exception:

                connection.rollback()

        raise SearchEngineError(
            f"Search run failed: {error}"
        ) from error

    finally:

        # Production connections should always be closed.
        connection.close()
