
import re
from urllib.parse import urlparse


def normalize(value):
    """Normalize text for duplicate comparison."""

    if value is None:
        return ""

    value = str(value).strip().lower()

    if value in {"", "nan", "none", "null"}:
        return ""

    return re.sub(r"[^a-z0-9]", "", value)


def normalize_linkedin(url):
    """Normalize LinkedIn URLs."""

    if not url:
        return ""

    url = str(url).strip().lower()

    if "linkedin.com/" not in url:
        return ""

    parsed = urlparse(
        url if url.startswith("http") else "https://" + url
    )

    return parsed.path.rstrip("/")


def merge_records(records, key_function):
    """Merge records sharing the same unique identifier."""

    merged = {}

    for record in records:

        key = key_function(record)

        if not key:
            key = str(len(merged)) + str(record)

        if key not in merged:
            merged[key] = record.copy()
            continue

        existing = merged[key]

        for field, value in record.items():

            if not value:
                continue

            if not existing.get(field):
                existing[field] = value

            elif field in ["Source File", "Sources"]:

                old = str(existing[field])
                new = str(value)

                sources = set(
                    item.strip()
                    for item in (old + ";" + new).split(";")
                    if item.strip()
                )

                existing[field] = "; ".join(sorted(sources))

            elif existing[field] != value:

                # Preserve conflicting information for review
                if field.endswith(" Notes"):
                    existing[field] += "; " + str(value)

    return list(merged.values())


def deduplicate_people(people):

    return merge_records(
        people,
        lambda person: (
            normalize_linkedin(
                person.get("LinkedIn Profile", "")
            )
            or normalize(person.get("Name", ""))
        )
    )


def deduplicate_organizations(organizations):

    return merge_records(
        organizations,
        lambda org: normalize(
            org.get("Company Name", "")
        )
    )


def deduplicate_jobs(jobs):

    return merge_records(
        jobs,
        lambda job: "|".join([
            normalize(job.get("Company", "")),
            normalize(job.get("Organization / Recruiter", "")),
            normalize(job.get("Role", "")),
            normalize(job.get("Location", ""))
        ])
    )


def deduplicate_all(data):

    data["people"] = deduplicate_people(data["people"])

    data["organizations"] = deduplicate_organizations(
        data["organizations"]
    )

    data["jobs"] = deduplicate_jobs(data["jobs"])

    data["role_families"] = merge_records(
        data["role_families"],
        lambda item: normalize(item.get("Role Family", ""))
    )

    return data
