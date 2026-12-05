
from pathlib import Path

from src.extractor import extract_all
from src.reader import read_all_files
from src.research_importer import import_all_research


def main():

    print("\nTESTING RESEARCH IMPORTER")

    datasets = read_all_files(Path("input"))

    data = extract_all(datasets)

    data.setdefault("research_evidence", [])

    print("\nIMPORTING ADDITIONAL RESEARCH...")

    data = import_all_research(
        Path("research_input"),
        data
    )

    print("\n========== IMPORT RESULTS ==========")

    print("People:", len(data["people"]))
    print("Organizations:", len(data["organizations"]))
    print("Research evidence:", len(data["research_evidence"]))
    print("Review records:", len(data["reviews"]))

    print("\nIMPORTED PEOPLE:")

    for person in data["people"][-5:]:

        print(
            person.get("Name"),
            "|",
            person.get("Company"),
            "|",
            person.get("Job Title")
        )

    print("\nIMPORTER TEST COMPLETED!")


if __name__ == "__main__":
    main()
