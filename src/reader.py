
import pandas as pd
from pathlib import Path


def read_csv_file(file_path):
    """Read CSV files with encoding fallback."""

    encodings = ["utf-8-sig", "utf-8", "cp1252", "latin1"]

    for encoding in encodings:
        try:
            return pd.read_csv(
                file_path,
                encoding=encoding,
                sep=None,
                engine="python"
            )
        except UnicodeDecodeError:
            continue

    raise ValueError(f"Unable to decode: {file_path.name}")


def read_all_files(input_folder):
    """Read every supported CSV and Excel file."""

    input_path = Path(input_folder)
    datasets = {}

    supported_extensions = {".csv", ".xlsx", ".xls"}

    for file_path in input_path.iterdir():

        if file_path.suffix.lower() not in supported_extensions:
            continue

        try:
            if file_path.suffix.lower() == ".csv":
                df = read_csv_file(file_path)

            else:
                df = pd.read_excel(file_path)

            # Remove completely empty rows and columns
            df = df.dropna(how="all")
            df = df.dropna(axis=1, how="all")

            datasets[file_path.name] = df

            print(f"\n[OK] {file_path.name}")
            print(f"Records: {len(df)}")
            print(f"Columns: {list(df.columns)}")

        except Exception as error:
            print(f"\n[ERROR] {file_path.name}: {error}")

    return datasets


if __name__ == "__main__":

    project_root = Path(__file__).resolve().parent.parent
    input_folder = project_root / "input"

    datasets = read_all_files(input_folder)

    print("\n================================")
    print("FILE READING COMPLETED")
    print("================================")

    print(f"Total files processed: {len(datasets)}")
