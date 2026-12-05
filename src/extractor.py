
import re
from urllib.parse import quote_plus


def clean_text(value):
    """Convert values into clean text."""
    if value is None:
        return ""

    text = str(value).strip()

    if text.lower() in {"nan", "none", "null"}:
        return ""

    return re.sub(r"\s+", " ", text)


def normalize(value):
    """Normalize text for matching and deduplication."""
    return re.sub(r"[^a-z0-9]", "", clean_text(value).lower())


def create_linkedin_search(name, company=""):
    """Generate a LinkedIn people search URL."""

    query = clean_text(name)

    if company:
        query += " " + clean_text(company)

    if not query:
        return ""

    return (
        "https://www.linkedin.com/search/results/people/"
        "?keywords=" + quote_plus(query)
    )


def find_column(df, possible_names):
    """Find a column using flexible column-name matching."""

    columns = {
        normalize(column): column
        for column in df.columns
    }

    for name in possible_names:
        key = normalize(name)

        if key in columns:
            return columns[key]

    return None


def extract_people(datasets):
    """Extract people and LinkedIn profile information."""

    people = []
    seen_profiles = set()

    for filename, df in datasets.items():

        name_col = find_column(
            df, ["Name", "Person Name", "Full Name"]
        )

        linkedin_col = find_column(
            df,
            ["LinkedIn Profile", "LinkedIn URL", "Profile URL"]
        )

        if not name_col:
            continue

        # Only treat a file as a people source
        # when it contains a LinkedIn profile column.
        if not linkedin_col:
            continue

        for _, row in df.iterrows():

            name = clean_text(row[name_col])
            profile = clean_text(row[linkedin_col])

            if not name:
                continue

            if not profile.startswith(
                ("https://www.linkedin.com/", "https://linkedin.com/")
            ):
                profile = ""

            profile_key = (
                normalize(profile)
                if profile
                else normalize(name)
            )

            if profile_key in seen_profiles:
                continue

            seen_profiles.add(profile_key)

            people.append({
                "Name": name,
                "Company": "",
                "Job Title": "",
                "Contact Category": "Unclassified",
                "LinkedIn Profile": profile,
                "LinkedIn Search": create_linkedin_search(name),
                "Matching Status": "Needs verification",
                "Source File": filename
            })

    return people


def extract_jobs(datasets):
    """Extract job opportunities and organization information."""

    jobs = []
    organizations = []
    reviews = []

    seen_organizations = set()

    for filename, df in datasets.items():

        organization_col = find_column(
            df,
            ["Organization / Recruiter", "Organization", "Company"]
        )

        role_col = find_column(
            df, ["Role", "Job Title", "Position"]
        )

        if not organization_col or not role_col:
            continue

        for _, row in df.iterrows():

            raw_organization = clean_text(
                row[organization_col]
            )

            role = clean_text(row[role_col])

            if not raw_organization and not role:
                continue

            # Do not assume ambiguous employers are confirmed companies.
            ambiguous_terms = [
                "unspecified employer",
                "unspecified healthtech employer",
                "company confidential",
                "confidential employer",
                "unknown employer"
            ]

            is_ambiguous = (
                not raw_organization
                or any(
                    term in raw_organization.lower()
                    for term in ambiguous_terms
                )
            )

            # Slash-separated entries may contain both
            # a recruiter and an undisclosed employer.
            if "/" in raw_organization:
                is_ambiguous = True

            company_name = (
                raw_organization
                if not is_ambiguous
                else ""
            )

            if company_name:
                company_key = normalize(company_name)

                if company_key not in seen_organizations:

                    seen_organizations.add(company_key)

                    organizations.append({
                        "Company Name": company_name,
                        "Digital Health Area": clean_text(
                            row.get("Digital Health Area", "")
                        ),
                        "Location": clean_text(
                            row.get("Location", "")
                        ),
                        "LinkedIn Company Search":
                            create_linkedin_search(company_name),
                        "Source File": filename
                    })

            if is_ambiguous:
                reviews.append({
                    "Record": raw_organization,
                    "Job Title": role,
                    "Reason": "Employer identity requires verification",
                    "Source File": filename
                })

            jobs.append({
                "Organization / Recruiter": raw_organization,
                "Company": company_name,
                "Role": role,
                "Digital Health Area": clean_text(
                    row.get("Digital Health Area", "")
                ),
                "Location": clean_text(
                    row.get("Location", "")
                ),
                "Employment Type": clean_text(
                    row.get("Employment Type", "")
                ),
                "Junior Suitability": clean_text(
                    row.get("Junior Suitability", "")
                ),
                "Status / Deadline": clean_text(
                    row.get("Status / Deadline", "")
                ),
                "Source": clean_text(
                    row.get("Source", "")
                ),
                "Source File": filename
            })

    return jobs, organizations, reviews


def extract_role_families(datasets):
    """Extract professional role-family reference data."""

    role_families = []

    for filename, df in datasets.items():

        family_col = find_column(
            df, ["Role family", "Role category"]
        )

        titles_col = find_column(
            df, ["Typical junior titles", "Junior titles"]
        )

        duties_col = find_column(
            df, ["What you actually do", "Responsibilities"]
        )

        requirements_col = find_column(
            df, ["Common entry requirements", "Requirements"]
        )

        if not family_col or not titles_col:
            continue

        for _, row in df.iterrows():

            family = clean_text(row[family_col])

            if not family:
                continue

            role_families.append({
                "Role Family": family,
                "Typical Junior Titles": clean_text(
                    row[titles_col]
                ),
                "Responsibilities": clean_text(
                    row[duties_col]
                ) if duties_col else "",
                "Entry Requirements": clean_text(
                    row[requirements_col]
                ) if requirements_col else "",
                "Source File": filename
            })

    return role_families


def extract_all(datasets):
    """Run all extraction functions."""

    people = extract_people(datasets)

    jobs, organizations, reviews = extract_jobs(datasets)

    role_families = extract_role_families(datasets)

    return {
        "people": people,
        "jobs": jobs,
        "organizations": organizations,
        "role_families": role_families,
        "reviews": reviews
    }
