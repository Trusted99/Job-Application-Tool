
from pathlib import Path
from datetime import datetime
import traceback

from src.reader import read_all_files
from src.extractor import extract_all
from src.classifier import classify_all
from src.deduplicator import deduplicate_all
from src.linkedin_matcher import match_all
from src.exporter import export_to_excel


def main():

    project_root = Path(__file__).resolve().parent

    input_folder = project_root / "input"
    output_folder = project_root / "output"
    logs_folder = project_root / "logs"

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
    print("====================================")

    try:

        # STEP 1: Read files
        print("\n[1/6] READING INPUT FILES...")

        datasets = read_all_files(input_folder)

        if not datasets:
            print("No supported CSV or Excel files found.")
            return

        # STEP 2: Extract information
        print("\n[2/6] EXTRACTING DATA...")

        data = extract_all(datasets)

        # STEP 3: Classify records
        print("\n[3/6] CLASSIFYING DATA...")

        data = classify_all(data)

        # STEP 4: Remove duplicates
        print("\n[4/6] REMOVING DUPLICATES...")

        data = deduplicate_all(data)

        # STEP 5: Generate LinkedIn searches
        print("\n[5/6] GENERATING LINKEDIN SEARCHES...")

        data = match_all(data)

        # Add unmatched people to verification records
        for person in data["people"]:

            if not person.get("LinkedIn Profile"):

                data["reviews"].append({
                    "Record": person.get("Name", ""),
                    "Job Title": person.get("Job Title", ""),
                    "Reason": "No actual LinkedIn profile URL supplied",
                    "Source File": person.get("Source File", "")
                })

            elif not person.get("Company") or (
                person.get("Company") == "Not identified"
            ):

                data["reviews"].append({
                    "Record": person.get("Name", ""),
                    "Job Title": person.get("Job Title", ""),
                    "Reason": "Company association not verified",
                    "Source File": person.get("Source File", "")
                })

        # STEP 6: Export workbook
        print("\n[6/6] GENERATING EXCEL WORKBOOK...")

        export_to_excel(data, output_file)

        # Summary
        summary = f"""
CSV JOB RESEARCH EXTRACTOR - PROCESSING REPORT

Date: {datetime.now()}

Files processed: {len(datasets)}

People extracted: {len(data['people'])}
Organizations extracted: {len(data['organizations'])}
Job opportunities extracted: {len(data['jobs'])}
Role families extracted: {len(data['role_families'])}
Records requiring review: {len(data['reviews'])}

Output file:
{output_file}

STATUS: SUCCESS
"""

        print(summary)

        with open(log_file, "a", encoding="utf-8") as file:
            file.write(summary + "\n" + "=" * 50 + "\n")

    except Exception as error:

        error_message = (
            f"\nPROCESSING FAILED: {error}\n"
            + traceback.format_exc()
        )

        print(error_message)

        with open(log_file, "a", encoding="utf-8") as file:
            file.write(error_message + "\n")


if __name__ == "__main__":
    main()
