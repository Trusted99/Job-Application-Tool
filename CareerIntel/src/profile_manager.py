
from urllib.parse import urlparse

from src.database import get_connection


def normalize_profile_url(profile_url):
    """Validate and normalize a LinkedIn profile URL."""

    profile_url = profile_url.strip()

    if not profile_url.startswith(("https://", "http://")):
        profile_url = "https://" + profile_url

    parsed = urlparse(profile_url)

    if parsed.netloc.lower() not in {
        "linkedin.com",
        "www.linkedin.com"
    }:
        raise ValueError("Please enter a valid LinkedIn URL.")

    if not parsed.path.strip("/"):
        raise ValueError("A LinkedIn profile URL is required.")

    return f"https://www.linkedin.com/{parsed.path.strip('/')}/"


def add_profile(profile_url, profile_name=None, profile_type="person"):
    """Save a LinkedIn profile."""

    normalized_url = normalize_profile_url(profile_url)

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO profiles (
                profile_url,
                profile_name,
                profile_type
            )
            VALUES (?, ?, ?)
        """, (normalized_url, profile_name, profile_type))

        connection.commit()

        return cursor.lastrowid

    finally:
        connection.close()


def get_all_profiles():
    """Retrieve all saved LinkedIn profiles."""

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT *
            FROM profiles
            ORDER BY created_at DESC
        """)

        return [dict(row) for row in cursor.fetchall()]

    finally:
        connection.close()


def delete_profile(profile_id):
    """Delete a saved LinkedIn profile."""

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            "DELETE FROM profiles WHERE id = ?",
            (profile_id,)
        )

        connection.commit()

        return cursor.rowcount > 0

    finally:
        connection.close()
