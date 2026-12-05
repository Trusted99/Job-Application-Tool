
import re
from difflib import SequenceMatcher


# Professional categories for networking contacts
CONTACT_CATEGORIES = {
    "Hiring Manager": [
        "hiring manager",
        "hiring lead",
        "recruiting manager",
        "recruitment manager",
        "talent acquisition manager",
        "talent acquisition lead"
    ],

    "Recruiter": [
        "recruiter",
        "recruitment specialist",
        "talent acquisition",
        "technical recruiter",
        "corporate recruiter"
    ],

    "HR Personnel": [
        "human resources",
        "hr manager",
        "hr director",
        "hr business partner",
        "people operations",
        "people and culture"
    ],

    "Department Head": [
        "head of department",
        "department head",
        "head of engineering",
        "head of digital health",
        "head of operations",
        "director of"
    ],

    "Executive": [
        "chief executive officer",
        "chief technology officer",
        "chief operating officer",
        "chief information officer",
        "ceo",
        "cto",
        "coo",
        "managing director",
        "president",
        "founder"
    ],

    "Employee": [
        "analyst",
        "associate",
        "specialist",
        "coordinator",
        "officer",
        "engineer",
        "consultant",
        "assistant",
        "administrator"
    ]
}


def clean(value):
    if value is None:
        return ""

    value = str(value).strip()

    if value.lower() in {"nan", "none", "null"}:
        return ""

    return re.sub(r"\s+", " ", value)


def classify_person(title):
    """
    Classify a person using their professional title.
    """

    title = clean(title).lower()

    if not title:
        return "Unclassified – Research Required", "None"

    # Prioritize specific categories over general employee titles.
    priority = [
        "Hiring Manager",
        "Recruiter",
        "HR Personnel",
        "Department Head",
        "Executive",
        "Employee"
    ]

    for category in priority:

        keywords = CONTACT_CATEGORIES[category]

        for keyword in keywords:

            if keyword in title:
                return category, "Keyword match"

    return "Unclassified – Research Required", "No match"


def normalize_text(text):
    """Normalize text for role matching."""

    return re.sub(
        r"[^a-z0-9 ]",
        " ",
        clean(text).lower()
    ).strip()


def classify_job(title, role_families):
    """
    Match job titles against the supplied
    role-family reference data.
    """

    title_normalized = normalize_text(title)

    if not title_normalized:
        return "Unclassified", "None"

    best_family = None
    best_score = 0

    for family in role_families:

        family_name = family["Role Family"]

        junior_titles = family["Typical Junior Titles"]

        # Split the reference titles into individual titles.
        reference_titles = [
            item.strip()
            for item in junior_titles.split(",")
            if item.strip()
        ]

        for reference in reference_titles:

            reference_normalized = normalize_text(reference)

            score = SequenceMatcher(
                None,
                title_normalized,
                reference_normalized
            ).ratio()

            # Also reward meaningful word overlap.
            title_words = set(title_normalized.split())
            reference_words = set(reference_normalized.split())

            if title_words and reference_words:
                overlap = len(
                    title_words.intersection(reference_words)
                ) / len(reference_words)

                score = max(score, overlap)

            if score > best_score:
                best_score = score
                best_family = family_name

    # Supplement reference matching with clear role keywords.
    keyword_families = {
        "Patient support & care coordination": [
            "patient support",
            "care coordinator",
            "health navigator",
            "patient success"
        ],

        "Digital health operations": [
            "project coordinator",
            "programme officer",
            "program officer",
            "implementation coordinator",
            "operations associate",
            "data entry",
            "program coordinator"
        ],

        "Healthcare data & analytics": [
            "healthcare data analyst",
            "health data analyst",
            "data analyst",
            "reporting analyst",
            "quality analyst"
        ],

        "Customer success & onboarding": [
            "customer success",
            "customer experience",
            "customer support",
            "client success",
            "onboarding"
        ],

        "Clinical research & trials": [
            "clinical research",
            "clinical trial"
        ],

        "Regulatory & quality": [
            "regulatory affairs",
            "document control",
            "quality associate"
        ],

        "Medical writing & content": [
            "medical writer",
            "medical content",
            "health content"
        ],

        "Community & outreach": [
            "community health",
            "outreach coordinator",
            "engagement associate"
        ]
    }

    for family, keywords in keyword_families.items():

        if any(keyword in title_normalized for keyword in keywords):

            return family, "Keyword match"

    # Require a meaningful similarity score.
    if best_family and best_score >= 0.55:

        return best_family, f"Reference similarity: {best_score:.0%}"

    return "Other / Emerging Technology", "No suitable role-family match"


for person in people:

    title = person.get("Job Title", "")
    existing_category = person.get("Contact Category", "")

    if title:

        category, method = classify_person(title)

        if category == "Unclassified – Research Required" and existing_category:
            person["Contact Category"] = existing_category
            person["Classification Method"] = "Imported category - needs verification"
        else:
            person["Contact Category"] = category
            person["Classification Method"] = method

    elif existing_category and existing_category != "Unclassified":

        person["Classification Method"] = "Imported category - needs verification"

    else:

        person["Contact Category"] = "Unclassified – Research Required"
        person["Classification Method"] = "No professional title supplied"


    return data
