
import pandas as pd
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import (
    Font, PatternFill, Alignment, Border, Side
)
from openpyxl.utils import get_column_letter


def export_to_excel(data, output_path):

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    

    sheets = {
        "Dashboard": pd.DataFrame([
            ["Metric", "Total"],
            ["People & Contacts", len(data["people"])],
            ["Organizations", len(data["organizations"])],
            ["Job Opportunities", len(data["jobs"])],
            ["Role Families", len(data["role_families"])],
            ["LinkedIn Research Queries", len(data.get("linkedin_research", []))],
            ["Match Candidates", len(data.get("match_candidates", []))],
            ["Records Requiring Review", len(data["reviews"])]
        ]),
        "People & Contacts": pd.DataFrame(data["people"]),
        "Organizations": pd.DataFrame(data["organizations"]),
        "Job Opportunities": pd.DataFrame(data["jobs"]),
        "Role Families": pd.DataFrame(data["role_families"]),
        "LinkedIn Research": pd.DataFrame(data.get("linkedin_research", [])),
        "Research Evidence": pd.DataFrame(data.get("research_evidence", [])),
        "Match Candidates": pd.DataFrame(data.get("match_candidates", [])),
        "Review & Verification": pd.DataFrame(data["reviews"])
    }

    with pd.ExcelWriter(
        output_path,
        engine="openpyxl"
    ) as writer:

        for sheet_name, dataframe in sheets.items():

            # Ensure empty sheets still have useful headers
            if dataframe.empty:
                dataframe = pd.DataFrame({
                    "Information": [
                        "No records available yet."
                    ]
                })

            dataframe.to_excel(
                writer,
                sheet_name=sheet_name,
                index=False
            )

    format_workbook(output_path)

    print(f"\nExcel workbook created: {output_path}")


def format_workbook(file_path):

    workbook = load_workbook(file_path)

    header_fill = PatternFill(
        "solid",
        fgColor="17365D"
    )

    header_font = Font(
        bold=True,
        color="FFFFFF",
        size=11
    )

    alternate_fill = PatternFill(
        "solid",
        fgColor="EAF1F8"
    )

    hyperlink_font = Font(
        color="0563C1",
        underline="single"
    )

    border = Border(
        bottom=Side(style="thin", color="D9E2F3")
    )

    for sheet in workbook.worksheets:

        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions

        for cell in sheet[1]:

            cell.fill = header_fill
            cell.font = header_font

            cell.alignment = Alignment(
                horizontal="center",
                vertical="center",
                wrap_text=True
            )

        sheet.row_dimensions[1].height = 32

        for row_index, row in enumerate(
            sheet.iter_rows(min_row=2),
            start=2
        ):

            for cell in row:

                cell.alignment = Alignment(
                    vertical="top",
                    wrap_text=True
                )

                cell.border = border

                if row_index % 2 == 0:
                    cell.fill = alternate_fill

                if (
                    isinstance(cell.value, str)
                    and cell.value.startswith("https://")
                ):

                    cell.hyperlink = cell.value
                    cell.font = hyperlink_font

        for column in sheet.columns:

            letter = get_column_letter(
                column[0].column
            )

            max_length = max(
                (
                    len(str(cell.value))
                    for cell in column
                    if cell.value is not None
                ),
                default=12
            )

            sheet.column_dimensions[letter].width = min(
                max(max_length + 3, 14),
                45
            )

    workbook.save(file_path)
