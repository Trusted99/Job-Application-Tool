from src.research_importer import import_all_research
from pathlib import Path
from datetime import datetime
import traceback

from src.reader import read_all_files
from src.extractor import extract_all
from src.classifier import classify_all
from src.deduplicator import deduplicate_all
from src.research_matcher import run_research_matching
from src.exporter import export_to_excel


def main():

    root = Path(__file__).resolve().parent

    input_folder = root / "input"
    output_folder = root / "output"
    logs_folder = root / "logs"

    output_folder.mkdir(exist_ok=True)
    logs_folder.mkdir(exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    output_file = (
        output_folder /
        f"Job_Research_Master_{timestamp}.xlsx"
    )

    log_file = logs_folder / "processing_log.txt"

    print("\n====================================")
    print(" CSV JOB RESEARCH EXTRACTOR")
    print(" ADVANCED RESEARCH EDITION")
    print("====================================")

    try:

        # STEP 1
        print("\n[1/6] READING FILES...")

        datasets = read_all_files(input_folder)

        if not datasets:
            print("No supported input files found.")
            return

        # STEP 2
        print("\n[2/6] EXTRACTING INFORMATION...")

        data = extract_all(datasets)
        # Import additional Perplexity and LinkedIn research
        print("\nIMPORTING ADDITIONAL RESEARCH...")

        data.setdefault("research_evidence", [])

        research_folder = root / "research_input"

        data = import_all_research(
            research_folder,
            data
        )

        # STEP 3
        print("\n[3/6] CLASSIFYING RECORDS...")

        data = classify_all(data)

        # STEP 4
        print("\n[4/6] REMOVING DUPLICATES...")

        data = deduplicate_all(data)

        # STEP 5
        print("\n[5/6] GENERATING LINKEDIN RESEARCH...")

        data = run_research_matching(data)

        print(
            "Research queries generated:",
            len(data["linkedin_research"])
        )

        print(
            "Potential matches identified:",
            len(data["match_candidates"])
        )

        # STEP 6
        print("\n[6/6] EXPORTING EXCEL WORKBOOK...")

        # Add records requiring verification
        for person in data["people"]:

            if not person.get("LinkedIn Profile"):

                data["reviews"].append({
                    "Record": person.get("Name", ""),
                    "Job Title": person.get("Job Title", ""),
                    "Reason": "LinkedIn profile URL missing",
                    "Source File": person.get("Source File", "")
                })

            if not person.get("Company") or (
                person.get("Company") == "Not identified"
            ):

                data["reviews"].append({
                    "Record": person.get("Name", ""),
                    "Job Title": person.get("Job Title", ""),
                    "Reason": "Company association not identified",
                    "Source File": person.get("Source File", "")
                })

        export_to_excel(data, output_file)

        summary = f"""
CSV JOB RESEARCH EXTRACTOR
ADVANCED RESEARCH EDITION

Date: {datetime.now()}

Files processed: {len(datasets)}

People: {len(data['people'])}
Organizations: {len(data['organizations'])}
Job opportunities: {len(data['jobs'])}
Role families: {len(data['role_families'])}

LinkedIn research queries: {len(data['linkedin_research'])}
Potential matches: {len(data['match_candidates'])}

Records requiring review: {len(data['reviews'])}

Output: {output_file}

STATUS: SUCCESS
"""

        print(summary)

        with open(
            log_file,
            "a",
            encoding="utf-8"
        ) as file:

            file.write(
                summary + "\n" + "=" * 60 + "\n"
            )

    except Exception as error:

        error_message = (
            f"\nPROCESSING FAILED: {error}\n"
            + traceback.format_exc()
        )

        print(error_message)

        with open(
            log_file,
            "a",
            encoding="utf-8"
        ) as file:

            file.write(error_message + "\n")


if __name__ == "__main__":
    main()
