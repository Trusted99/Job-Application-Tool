
from urllib.parse import quote_plus
from difflib import SequenceMatcher
import re


TARGET_ROLES = {
    "Recruiter": [
        "Recruiter",
        "Talent Acquisition Specialist",
        "Recruitment Manager"
    ],
    "Hiring Manager": [
        "Hiring Manager",
        "Hiring Lead",
        "Recruiting Manager"
    ],
    "HR Personnel": [
        "HR Manager",
        "HR Director",
        "People Operations Manager"
    ],
    "Department Head": [
        "Head of Department",
        "Head of Digital Health",
        "Head of Operations"
    ],
    "Executive": [
        "CEO",
        "Managing Director",
        "Chief Operating Officer"
    ],
    "Employee": [
        "Digital Health Specialist",
        "Healthcare Data Analyst",
        "Clinical Research Associate"
    ]
}


def clean(value):
    if value is None:
        return ""

    value = str(value).strip()

    if value.lower() in {"nan", "none", "null"}:
        return ""

    return re.sub(r"\s+", " ", value)


def normalize(value):
    return re.sub(
        r"[^a-z0-9]",
        "",
        clean(value).lower()
    )


def linkedin_people_url(query):
    return (
        "https://www.linkedin.com/search/results/people/"
        "?keywords=" + quote_plus(query)
    )


def linkedin_company_url(query):
    return (
        "https://www.linkedin.com/search/results/companies/"
        "?keywords=" + quote_plus(query)
    )


def google_public_profile_url(query):
    search_query = f'site:linkedin.com/in/ "{query}"'

    return (
        "https://www.google.com/search?q="
        + quote_plus(search_query)
    )


def generate_research_queries(data):
    """
    Generate targeted research queries for every
    organization and existing person.
    """

    research = []

    # Research people associated with each company
    for organization in data["organizations"]:

        company = clean(
            organization.get("Company Name", "")
        )

        if not company:
            continue

        for category, titles in TARGET_ROLES.items():

            title_query = " OR ".join(
                f'"{title}"' for title in titles
            )

            query = f'({title_query}) AND "{company}"'

            research.append({
                "Research Type": "Company People Search",
                "Company": company,
                "Target Category": category,
                "Search Query": query,
                "LinkedIn Search": linkedin_people_url(query),
                "Google Public Profile Search":
                    google_public_profile_url(query),
                "Research Status": "Not started"
            })

        research.append({
            "Research Type": "Company Page Search",
            "Company": company,
            "Target Category": "Organization",
            "Search Query": company,
            "LinkedIn Search": linkedin_company_url(company),
            "Google Public Profile Search": "",
            "Research Status": "Not started"
        })

    # Research every existing person
    for person in data["people"]:

        name = clean(person.get("Name", ""))
        company = clean(person.get("Company", ""))

        if not name:
            continue

        query = name

        if company and company.lower() != "not identified":
            query += " " + company

        research.append({
            "Research Type": "Individual Profile Search",
            "Company": company or "Not identified",
            "Target Category": person.get(
                "Contact Category", "Unclassified"
            ),
            "Search Query": query,
            "LinkedIn Search": linkedin_people_url(query),
            "Google Public Profile Search":
                google_public_profile_url(query),
            "Research Status": "Not started"
        })

    return research


def company_similarity(person_company, target_company):

    first = normalize(person_company)
    second = normalize(target_company)

    if not first or not second:
        return 0

    if first == second:
        return 1.0

    return SequenceMatcher(
        None, first, second
    ).ratio()


def role_matches(title, category):

    title = clean(title).lower()

    if not title:
        return False

    keywords = TARGET_ROLES.get(category, [])

    return any(
        keyword.lower() in title
        for keyword in keywords
    )


def score_person_company_match(
    person,
    organization,
    target_category=None
):
    """
    Calculate an evidence-based matching score.

    A score is a research priority indicator,
    not proof of employment.
    """

    score = 0
    evidence = []

    person_company = clean(person.get("Company", ""))
    target_company = clean(
        organization.get("Company Name", "")
    )

    name = clean(person.get("Name", ""))
    profile = clean(person.get("LinkedIn Profile", ""))
    title = clean(person.get("Job Title", ""))

    # Company association evidence: 50 points
    similarity = company_similarity(
        person_company,
        target_company
    )

    if similarity == 1.0:

        score += 50

        evidence.append(
            "Exact company association in person record"
        )

    elif similarity >= 0.88:

        score += 35

        evidence.append(
            f"Possible company-name match ({similarity:.0%})"
        )

    # Professional title evidence: 30 points
    if title and target_category:

        if role_matches(title, target_category):

            score += 30

            evidence.append(
                "Professional title matches target category"
            )

    # Profile identity completeness: 20 points
    if name and profile.startswith("https://"):

        score += 20

        evidence.append(
            "Name and LinkedIn profile URL available"
        )

    if score >= 80:
        confidence = "High"

    elif score >= 60:
        confidence = "Moderate"

    else:
        confidence = "Low"

    verification = clean(
        person.get("Verification Status", "")
    ).lower()

    if verification in {"verified", "confirmed"}:
        status = "Verified"
    else:
        status = "Suggested - Verify"

    return {
        "Person Name": name,
        "Person Company": person_company,
        "Target Company": target_company,
        "Job Title": title,
        "Target Category": target_category or "",
        "LinkedIn Profile": profile,
        "Match Score": score,
        "Confidence": confidence,
        "Matching Evidence": "; ".join(evidence),
        "Verification Status": status
    }


def generate_match_candidates(data):
    """
    Generate candidates only when a person has
    a possible company association in their record.

    Do not invent associations from unrelated records.
    """

    candidates = []

    for person in data["people"]:

        company = clean(person.get("Company", ""))

        if not company or company.lower() == "not identified":
            continue

        for organization in data["organizations"]:

            result = score_person_company_match(
                person,
                organization,
                person.get("Contact Category")
            )

            if result["Match Score"] > 0:
                candidates.append(result)

    return candidates


def run_research_matching(data):

    data["linkedin_research"] = generate_research_queries(data)

    data["match_candidates"] = generate_match_candidates(data)

    return data
