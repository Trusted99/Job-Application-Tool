
from urllib.parse import quote_plus


def linkedin_people_search(name, company=""):
    """Search for an individual on LinkedIn."""

    query = name

    if company:
        query += " " + company

    return (
        "https://www.linkedin.com/search/results/people/"
        "?keywords=" + quote_plus(query)
    )


def linkedin_company_search(company):
    """Search for a company on LinkedIn."""

    if not company:
        return ""

    return (
        "https://www.linkedin.com/search/results/companies/"
        "?keywords=" + quote_plus(company)
    )


def linkedin_role_search(company, role):
    """Search for professionals by company and role."""

    query = f"{role} {company}"

    return (
        "https://www.linkedin.com/search/results/people/"
        "?keywords=" + quote_plus(query)
    )


def enrich_people(people):
    """Generate LinkedIn search links for every person."""

    for person in people:

        name = person.get("Name", "")
        company = person.get("Company", "")
        category = person.get("Contact Category", "")

        person["Individual Search"] = linkedin_people_search(
            name
        )

        person["Company-Specific Search"] = (
            linkedin_people_search(name, company)
            if company else ""
        )

        person["Company"] = company or "Not identified"

        person["Matching Status"] = (
            "Company association requires verification"
            if not company
            else "Suggested association - verify"
        )

    return people


def enrich_organizations(organizations):
    """Generate company and recruitment searches."""

    for organization in organizations:

        company = organization.get("Company Name", "")

        organization["LinkedIn Company Page Search"] = (
            linkedin_company_search(company)
        )

        organization["Recruiter Search"] = (
            linkedin_role_search(company, "Recruiter")
        )

        organization["Hiring Manager Search"] = (
            linkedin_role_search(company, "Hiring Manager")
        )

        organization["HR Manager Search"] = (
            linkedin_role_search(company, "HR Manager")
        )

        organization["Department Head Search"] = (
            linkedin_role_search(company, "Head of Department")
        )

    return organizations


def match_all(data):

    data["people"] = enrich_people(data["people"])

    data["organizations"] = enrich_organizations(
        data["organizations"]
    )

    return data
