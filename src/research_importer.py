
import re
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd


SUPPORTED_FILES = {".csv", ".xlsx", ".xls", ".txt", ".md"}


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


def find_column(df, aliases):
    columns = {
        normalize(column): column
        for column in df.columns
    }

    for alias in aliases:
        key = normalize(alias)

        if key in columns:
            return columns[key]

    return None


def valid_linkedin_profile(url):
    url = clean(url)

    if not url:
        return ""

    if not url.startswith(("http://", "https://")):
        return ""

    parsed = urlparse(url)

    if parsed.netloc.lower() not in {
        "linkedin.com",
        "www.linkedin.com"
    }:
        return ""

    if not parsed.path.lower().startswith("/in/"):
        return ""

    return url


def valid_linkedin_company(url):
    url = clean(url)

    if not url.startswith(("http://", "https://")):
        return ""

    parsed = urlparse(url)

    if parsed.netloc.lower() not in {
        "linkedin.com",
        "www.linkedin.com"
    }:
        return ""

    if not parsed.path.lower().startswith("/company/"):
        return ""

    return url


def read_research_file(path):

    extension = path.suffix.lower()

    if extension == ".csv":

        for encoding in ["utf-8-sig", "utf-8", "cp1252", "latin1"]:

            try:
                return pd.read_csv(
                    path,
                    encoding=encoding,
                    sep=None,
                    engine="python"
                )
            except UnicodeDecodeError:
                continue

        raise ValueError("Unable to read CSV encoding")

    if extension in {".xlsx", ".xls"}:
        return pd.read_excel(path)

    return None


def import_structured_file(path, data):

    df = read_research_file(path)

    if df is None:
        return

    name_col = find_column(
        df,
        ["Name", "Full Name", "Person Name", "Contact Name"]
    )

    company_col = find_column(
        df,
        ["Company", "Organization", "Employer", "Current Company"]
    )

    title_col = find_column(
        df,
        ["Job Title", "Position", "Title", "Current Role", "Role"]
    )

    profile_col = find_column(
        df,
        ["LinkedIn Profile", "LinkedIn URL", "Profile URL"]
    )

    company_url_col = find_column(
        df,
        ["Company LinkedIn", "Company LinkedIn URL", "LinkedIn Company URL"]
    )

    category_col = find_column(
        df,
        ["Contact Category", "Category", "Professional Category"]
    )

    location_col = find_column(
        df,
        ["Location", "Country", "Region"]
    )

    source_col = find_column(
        df,
        ["Research Source", "Source", "Source URL"]
    )

    evidence_col = find_column(
        df,
        ["Evidence / Notes", "Evidence", "Research Notes", "Notes"]
    )

    status_col = find_column(
        df,
        ["Verification Status", "Verification", "Review Status"]
    )

    for _, row in df.iterrows():

        name = clean(row[name_col]) if name_col else ""
        company = clean(row[company_col]) if company_col else ""
        title = clean(row[title_col]) if title_col else ""

        profile = (
            valid_linkedin_profile(row[profile_col])
            if profile_col else ""
        )

        company_url = (
            valid_linkedin_company(row[company_url_col])
            if company_url_col else ""
        )

        category = (
            clean(row[category_col])
            if category_col else ""
        )

        location = (
            clean(row[location_col])
            if location_col else ""
        )

        source = (
            clean(row[source_col])
            if source_col else ""
        )

        evidence = (
            clean(row[evidence_col])
            if evidence_col else ""
        )

        # Imported records always need review
        # unless a person explicitly verifies them later.
        imported_status = (
            clean(row[status_col])
            if status_col else ""
        )

        if name or profile:

            data["people"].append({

                "Name": name,
                "Company": company,
                "Job Title": title,
                "Contact Category": category or "Unclassified",
                "LinkedIn Profile": profile,
                "LinkedIn Search": "",
                "Matching Status": "Imported - Verify",
                "Verification Status": (
                    "Verified"
                    if imported_status.lower() in {
                        "manually verified",
                        "verified by user"
                    }
                    else "Pending verification"
                ),
                "Location": location,
                "Evidence / Notes": evidence,
                "Research Source": source,
                "Source File": path.name
            })

            if not profile:
                data["reviews"].append({
                    "Record": name,
                    "Job Title": title,
                    "Reason": "Imported person has no valid LinkedIn profile URL",
                    "Source File": path.name
                })

        if company:

            data["organizations"].append({

                "Company Name": company,
                "Digital Health Area": "",
                "Location": location,
                "LinkedIn Company Search": company_url,
                "Evidence / Notes": evidence,
                "Research Source": source,
                "Source File": path.name
            })

        if name or company or profile:

            data["research_evidence"].append({

                "Name": name,
                "Company": company,
                "Job Title": title,
                "Profile URL": profile,
                "Company URL": company_url,
                "Evidence": evidence,
                "Research Source": source,
                "Source File": path.name
            })


def import_text_file(path, data):
    """Extract LinkedIn URLs and preserve surrounding text."""

    content = path.read_text(
        encoding="utf-8-sig",
        errors="replace"
    )

    pattern = re.compile(
        r"https?://(?:www\.)?linkedin\.com/"
        r"(?:in|company)/[^\s<>\"']+",
        re.IGNORECASE
    )

    for match in pattern.finditer(content):

        url = match.group(0).rstrip(".,;)]}")

        start = max(0, match.start() - 250)
        end = min(len(content), match.end() + 250)

        context = content[start:end].strip()

        parsed = urlparse(url)

        if parsed.path.lower().startswith("/in/"):

            profile = valid_linkedin_profile(url)

            data["reviews"].append({
                "Record": url,
                "Job Title": "",
                "Reason": "LinkedIn profile found in unstructured text; identify and verify person",
                "Research Context": context,
                "Source File": path.name
            })

        else:

            profile = valid_linkedin_company(url)

            data["reviews"].append({
                "Record": url,
                "Job Title": "",
                "Reason": "LinkedIn company page found in unstructured text; identify organization",
                "Research Context": context,
                "Source File": path.name
            })

        data["research_evidence"].append({
            "Name": "",
            "Company": "",
            "Job Title": "",
            "Profile URL": profile if "/in/" in parsed.path.lower() else "",
            "Company URL": profile if "/company/" in parsed.path.lower() else "",
            "Evidence": context,
            "Research Source": "Text research",
            "Source File": path.name
        })


def import_all_research(folder, data):

    folder = Path(folder)

    folder.mkdir(parents=True, exist_ok=True)

    imported_files = 0

    for path in folder.iterdir():

        if path.suffix.lower() not in SUPPORTED_FILES:
            continue

        try:

            if path.suffix.lower() in {".txt", ".md"}:

                import_text_file(path, data)

            else:

                import_structured_file(path, data)

            imported_files += 1

            print(f"[IMPORTED] {path.name}")

        except Exception as error:

            print(f"[ERROR] {path.name}: {error}")

            data["reviews"].append({
                "Record": path.name,
                "Job Title": "",
                "Reason": f"Import failed: {error}",
                "Source File": path.name
            })

    print(
        f"\nResearch files imported: {imported_files}"
    )

    return data
