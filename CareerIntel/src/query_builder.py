
from collections import defaultdict
from urllib.parse import urlparse
import re

from src.keyword_engine import get_keywords


# ============================================================
# CONFIGURATION
# ============================================================

DEFAULT_QUERY_LIMIT = 50

CATEGORY_PRIORITY = {
    "job_search_strategies": 10,
    "recruitment_hiring": 10,
    "cv_resume_ats": 9,
    "linkedin_personal_branding": 9,
    "networking_referrals": 8,
    "interview_preparation": 9,
    "career_development": 8,
    "application_positioning": 9,
    "job_market_opportunities": 8
}


# ============================================================
# PROFILE IDENTIFICATION
# ============================================================

def extract_profile_identifier(profile_url):
    """Extract a readable identifier from a LinkedIn URL."""

    parsed = urlparse(profile_url)

    path_parts = [
        part for part in parsed.path.split("/")
        if part
    ]

    if len(path_parts) >= 2:
        identifier = path_parts[1]
    elif path_parts:
        identifier = path_parts[0]
    else:
        identifier = ""

    identifier = re.sub(
        r"[-_]+",
        " ",
        identifier
    )

    identifier = re.sub(
        r"\d+$",
        "",
        identifier
    ).strip()

    return identifier


# ============================================================
# QUERY GENERATION
# ============================================================

def build_profile_query(profile_term, keyword):
    """Generate a profile-specific LinkedIn post query."""

    return (
        f'site:linkedin.com/posts/ '
        f'"{profile_term}" "{keyword}"'
    )


def build_broad_query(keyword):
    """Generate a broader LinkedIn post discovery query."""

    return (
        f'site:linkedin.com/posts/ "{keyword}"'
    )


def build_contextual_query(keyword):
    """Generate a query using additional career context."""

    return (
        f'site:linkedin.com/posts/ '
        f'"{keyword}" '
        f'(recruiter OR hiring OR career)'
    )


# ============================================================
# QUERY COLLECTION
# ============================================================

def generate_queries(
    profile,
    limit=DEFAULT_QUERY_LIMIT,
    category=None
):
    """
    Generate prioritized search queries for a LinkedIn profile.

    Queries are distributed across categories to prevent
    one category from dominating the search process.
    """

    if limit < 1:
        raise ValueError("Query limit must be at least 1.")

    profile_url = profile["profile_url"]

    profile_term = (
        profile.get("profile_name")
        or extract_profile_identifier(profile_url)
    )

    if not profile_term:
        raise ValueError(
            "Unable to identify the LinkedIn profile."
        )

    keywords = get_keywords(
        category=category,
        active_only=True
    )

    if not keywords:
        return []

    grouped_keywords = defaultdict(list)

    for item in keywords:
        grouped_keywords[item["category"]].append(item)

    # Sort categories by research priority.
    categories = sorted(
        grouped_keywords.keys(),
        key=lambda item: CATEGORY_PRIORITY.get(item, 5),
        reverse=True
    )

    query_results = []
    seen_queries = set()

    # Three search strategies per keyword.
    strategies = [
        ("profile_specific", 10, True),
        ("broad_discovery", 7, False),
        ("contextual_discovery", 6, False)
    ]

    # Round-robin category distribution.
    keyword_positions = {
        category_name: 0
        for category_name in categories
    }

    while len(query_results) < limit:

        added_in_round = False

        for category_name in categories:

            position = keyword_positions[category_name]
            category_keywords = grouped_keywords[category_name]

            if position >= len(category_keywords):
                continue

            item = category_keywords[position]

            keyword_positions[category_name] += 1

            added_in_round = True

            for strategy, priority, use_profile in strategies:

                if len(query_results) >= limit:
                    break

                if use_profile:
                    query = build_profile_query(
                        profile_term,
                        item["keyword"]
                    )

                elif strategy == "broad_discovery":
                    query = build_broad_query(
                        item["keyword"]
                    )

                else:
                    query = build_contextual_query(
                        item["keyword"]
                    )

                normalized = query.lower().strip()

                if normalized in seen_queries:
                    continue

                seen_queries.add(normalized)

                query_results.append({
                    "query": query,
                    "keyword": item["keyword"],
                    "category": category_name,
                    "strategy": strategy,
                    "priority": priority + CATEGORY_PRIORITY.get(
                        category_name, 5
                    ),
                    "profile_url": profile_url
                })

        if not added_in_round:
            break

    # Highest priority first, maintaining stable order.
    query_results.sort(
        key=lambda item: item["priority"],
        reverse=True
    )

    return query_results[:limit]


# ============================================================
# QUERY STATISTICS
# ============================================================

def get_query_statistics(queries):
    """Summarize generated search queries."""

    categories = defaultdict(int)
    strategies = defaultdict(int)

    for item in queries:
        categories[item["category"]] += 1
        strategies[item["strategy"]] += 1

    return {
        "total_queries": len(queries),
        "categories": dict(categories),
        "strategies": dict(strategies)
    }
