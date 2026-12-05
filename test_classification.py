
from pathlib import Path

from src.reader import read_all_files
from src.extractor import extract_all
from src.classifier import classify_all


def main():

    input_folder = Path("input")

    print("\nREADING FILES...")
    datasets = read_all_files(input_folder)

    print("\nEXTRACTING DATA...")
    extracted_data = extract_all(datasets)

    print("\nCLASSIFYING DATA...")
    classified_data = classify_all(extracted_data)

    print("\n========== CLASSIFICATION RESULTS ==========")

    for category, records in classified_data.items():

        print(f"{category}: {len(records)} records")

    print("\n========== JOB CLASSIFICATION ==========")

    for job in classified_data["jobs"]:

        print(
            f"{job['Role']} "
            f"--> {job['Role Family']}"
        )

    print("\n========== PEOPLE CLASSIFICATION ==========")

    for person in classified_data["people"][:5]:

        print(
            f"{person['Name']} "
            f"--> {person['Contact Category']}"
        )

    print("\nCLASSIFICATION COMPLETED SUCCESSFULLY!")


if __name__ == "__main__":
    main()
