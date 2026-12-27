import re
from difflib import SequenceMatcher

CONTACT_CATEGORIES = {
    "Hiring Manager": ["hiring manager", "hiring lead", "recruiting manager", "recruitment manager", "talent acquisition manager", "talent acquisition lead"],
    "Recruiter": ["recruiter", "recruitment specialist", "talent acquisition", "technical recruiter", "corporate recruiter"],
    "HR Personnel": ["human resources", "hr manager", "hr director", "hr business partner", "people operations", "people and culture"],
    "Department Head": ["head of department", "department head", "head of engineering", "head of digital health", "head of operations", "director of"],
    "Executive": ["chief executive officer", "chief technology officer", "chief operating officer", "chief information officer", "ceo", "cto", "coo", "managing director", "president", "founder"],
    "Employee": ["analyst", "associate", "specialist", "coordinator", "officer", "engineer", "consultant", "assistant", "administrator"],
}

def clean(value):
    if value is None:
        return ""
    value = str(value).strip()
    if value.lower() in {"nan", "none", "null"}:
        return ""
    return re.sub(r"\s+", " ", value)

def classify_person(title):
    title = clean(title).lower()
    if not title:
        return "Unclassified - Research Required", "None"
    for category in ("Hiring Manager", "Recruiter", "HR Personnel", "Department Head", "Executive", "Employee"):
        if any(keyword in title for keyword in CONTACT_CATEGORIES[category]):
            return category, "Keyword match"
    return "Unclassified - Research Required", "No match"

def normalize_text(text):
    return re.sub(r"[^a-z0-9 ]", " ", clean(text).lower()).strip()

def classify_job(title, role_families):
    title_normalized = normalize_text(title)
    if not title_normalized:
        return "Unclassified", "None"
    best_family = None
    best_score = 0
    for family in role_families:
        references = [item.strip() for item in family.get("Typical Junior Titles", "").split(",") if item.strip()]
        for reference in references:
            reference_normalized = normalize_text(reference)
            score = SequenceMatcher(None, title_normalized, reference_normalized).ratio()
            title_words = set(title_normalized.split())
            reference_words = set(reference_normalized.split())
            if title_words and reference_words:
                score = max(score, len(title_words.intersection(reference_words)) / len(reference_words))
            if score > best_score:
                best_score, best_family = score, family.get("Role Family")
    keyword_families = {
        "Patient support & care coordination": ["patient support", "care coordinator", "health navigator", "patient success"],
        "Digital health operations": ["project coordinator", "programme officer", "program officer", "implementation coordinator", "operations associate", "data entry", "program coordinator"],
        "Healthcare data & analytics": ["healthcare data analyst", "health data analyst", "data analyst", "reporting analyst", "quality analyst"],
        "Customer success & onboarding": ["customer success", "customer experience", "customer support", "client success", "onboarding"],
        "Clinical research & trials": ["clinical research", "clinical trial"],
        "Regulatory & quality": ["regulatory affairs", "document control", "quality associate"],
        "Medical writing & content": ["medical writer", "medical content", "health content"],
        "Community & outreach": ["community health", "outreach coordinator", "engagement associate"],
    }
    for family, keywords in keyword_families.items():
        if any(keyword in title_normalized for keyword in keywords):
            return family, "Keyword match"
    if best_family and best_score >= 0.55:
        return best_family, f"Reference similarity: {best_score:.0%}"
    return "Other / Emerging Technology", "No suitable role-family match"

def classify_all(data):
    """Classify extracted people and job opportunities in pipeline data."""
    for person in data.get("people", []):
        title = person.get("Job Title", "")
        existing_category = person.get("Contact Category", "")
        if title:
            category, method = classify_person(title)
            if category == "Unclassified - Research Required" and existing_category:
                person["Contact Category"] = existing_category
                person["Classification Method"] = "Imported category - needs verification"
            else:
                person["Contact Category"] = category
                person["Classification Method"] = method
        elif existing_category and existing_category != "Unclassified":
            person["Classification Method"] = "Imported category - needs verification"
        else:
            person["Contact Category"] = "Unclassified - Research Required"
            person["Classification Method"] = "No professional title supplied"
    role_families = data.get("role_families", [])
    for job in data.get("jobs", []):
        title = job.get("Job Title") or job.get("Title") or ""
        if title:
            category, method = classify_job(title, role_families)
            job["Role Family"] = category
            job["Classification Method"] = method
    return data
