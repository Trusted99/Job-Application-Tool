from pathlib import Path
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

OUT = Path(__file__).resolve().parent / "Career_Intelligence_Hub_CLI_User_Manual.docx"
BLUE, LIGHT, DARK = "2E74B5", "E8EEF5", "1F4D78"

def shade(cell, color):
    pr = cell._tc.get_or_add_tcPr(); node = OxmlElement("w:shd"); node.set(qn("w:fill"), color); pr.append(node)

def widths(table, values):
    table.alignment = WD_TABLE_ALIGNMENT.LEFT; table.autofit = False
    grid = table._tbl.tblGrid
    for child in list(grid): grid.remove(child)
    for value in values:
        col = OxmlElement("w:gridCol"); col.set(qn("w:w"), str(int(value.twips))); grid.append(col)
    for row in table.rows:
        for cell, value in zip(row.cells, values):
            cell.width = value
            tcw = cell._tc.get_or_add_tcPr().first_child_found_in("w:tcW")
            if tcw is None: tcw = OxmlElement("w:tcW"); cell._tc.get_or_add_tcPr().append(tcw)
            tcw.set(qn("w:w"), str(int(value.twips))); tcw.set(qn("w:type"), "dxa")

def table(doc, headers, rows, widths_in):
    t = doc.add_table(rows=1, cols=len(headers)); t.style = "Table Grid"
    for cell, text in zip(t.rows[0].cells, headers):
        shade(cell, LIGHT); cell.text = text
        for run in cell.paragraphs[0].runs: run.bold = True; run.font.color.rgb = RGBColor.from_string(DARK)
    for row in rows:
        cells = t.add_row().cells
        for cell, text in zip(cells, row): cell.text = str(text)
    widths(t, [Inches(x) for x in widths_in]); doc.add_paragraph().paragraph_format.space_after = Pt(1)

def h(doc, text, level=1): doc.add_heading(text, level=level)
def p(doc, text): doc.add_paragraph(text)
def bullet(doc, text): doc.add_paragraph(text, style="List Bullet")
def code(doc, text):
    q = doc.add_paragraph(style="Code Block"); q.add_run(text)

def command(doc, title, purpose, syntax, options=(), examples=(), note=None):
    h(doc, title, 2); p(doc, purpose); table(doc, ["Item", "Details"], [("Syntax", syntax)], [1.35, 5.15])
    if options:
        h(doc, "Options and arguments", 3); table(doc, ["Name", "Description"], options, [2.1, 4.4])
    if examples:
        h(doc, "Examples", 3)
        for item in examples: code(doc, item)
    if note: p(doc, "Note: " + note)

template = Path(r"C:\Users\user\AppData\Local\Programs\Python\Python312\Lib\site-packages\docx\templates\default-docx-template")
doc = Document(str(template)); sec = doc.sections[0]
sec.top_margin = Inches(.8); sec.bottom_margin = Inches(.75); sec.left_margin = Inches(1); sec.right_margin = Inches(1)
normal = doc.styles["Normal"]; normal.font.name = "Calibri"; normal.font.size = Pt(11); normal.paragraph_format.space_after = Pt(6); normal.paragraph_format.line_spacing = 1.25
for name, size, color in (("Heading 1", 16, BLUE), ("Heading 2", 13, BLUE), ("Heading 3", 12, DARK)):
    style = doc.styles[name]; style.font.name = "Calibri"; style.font.size = Pt(size); style.font.bold = True; style.font.color.rgb = RGBColor.from_string(color)
style = doc.styles.add_style("Code Block", 1); style.font.name = "Consolas"; style.font.size = Pt(9); style.font.color.rgb = RGBColor.from_string("333333")
style.paragraph_format.left_indent = Inches(.2); style.paragraph_format.space_after = Pt(6)
footer = sec.footer.paragraphs[0]; footer.alignment = WD_ALIGN_PARAGRAPH.CENTER; footer.add_run("Career Intelligence Hub - CLI User Manual").font.size = Pt(9)

q = doc.add_paragraph(); q.alignment = WD_ALIGN_PARAGRAPH.CENTER; q.paragraph_format.space_before = Pt(80); r = q.add_run("Career Intelligence Hub"); r.bold = True; r.font.size = Pt(28); r.font.color.rgb = RGBColor.from_string(BLUE)
q = doc.add_paragraph(); q.alignment = WD_ALIGN_PARAGRAPH.CENTER; r = q.add_run("Complete CLI User Manual"); r.bold = True; r.font.size = Pt(20); r.font.color.rgb = RGBColor.from_string(DARK)
q = doc.add_paragraph(); q.alignment = WD_ALIGN_PARAGRAPH.CENTER; q.add_run("Actual commands implemented in app/career_intelligence/cli/main.py").italic = True
doc.add_page_break()

h(doc, "How to launch the CLI")
code(doc, "cd C:\\Users\\user\\Desktop\\CSV_Job_Research_Extractor\\career-intelligence-hub\n..\\venv\\Scripts\\Activate.ps1\npip install -e .\ncareer --help")
p(doc, "If career is not recognized, use the module form:")
code(doc, "$env:PYTHONPATH = \"app\"\npython -m career_intelligence.cli.main --help")
h(doc, "Command tree")
code(doc, "career\n|-- status\n|-- db check\n|-- profile create|show\n|-- tracks add|list|show|edit|archive\n|-- roles add|list|show|edit|enable|disable|archive\n|-- search-profiles create|list|show|edit\n|   `-- terms add|list|edit|remove\n|-- discovery run|latest|history\n|-- intelligence market|track|employer|problem|opportunity\n`-- portfolio report|readiness")
h(doc, "Important concepts")
for item in ["IDs are numeric database identifiers used by show, edit and report commands.", "Archive and disable preserve records; they do not delete them.", "Discovery commands record provider runs, skips, errors and job counts.", "Intelligence reports distinguish observed evidence from inferred relationships.", "Portfolio reports distinguish planned, produced, published and verified artifacts."]:
    bullet(doc, item)

h(doc, "1. Application and database")
command(doc, "career --help", "Display root help and command groups.", "career --help", examples=["career --help"])
command(doc, "career status", "Display application configuration status.", "career status", examples=["career status"])
command(doc, "career db check", "Check database connectivity.", "career db check", examples=["career db check"])

h(doc, "2. Candidate profile")
command(doc, "career profile create", "Create the candidate profile.", "career profile create", examples=["career profile create"], note="Prompts for name, email, location and professional summary.")
command(doc, "career profile show", "Display the candidate profile.", "career profile show", examples=["career profile show"])

h(doc, "3. Career tracks")
command(doc, "career tracks add", "Create a career track.", "career tracks add", examples=["career tracks add"])
command(doc, "career tracks list", "List career tracks.", "career tracks list [--all]", [("--all", "Include inactive tracks.")], ["career tracks list", "career tracks list --all"])
command(doc, "career tracks show", "Show a track and its roles.", "career tracks show TRACK_ID", [("TRACK_ID", "Numeric career-track ID.")], ["career tracks show 1"])
command(doc, "career tracks edit", "Edit a track.", "career tracks edit TRACK_ID", [("TRACK_ID", "Numeric career-track ID.")], ["career tracks edit 1"])
command(doc, "career tracks archive", "Archive a track without deleting it.", "career tracks archive TRACK_ID", [("TRACK_ID", "Numeric career-track ID.")], ["career tracks archive 1"], "Prompts for confirmation.")

h(doc, "4. Job roles")
command(doc, "career roles add", "Create a role under a career track.", "career roles add", examples=["career roles add"], note="Prompts for track ID, title, description and seniority.")
command(doc, "career roles list", "List roles, optionally filtered by track.", "career roles list [--track-id TRACK_ID] [--all] [--archived]", [("--track-id", "Filter by track."), ("--all", "Include inactive roles."), ("--archived", "Include archived roles.")], ["career roles list", "career roles list --track-id 1 --all"])
for name, purpose in [("show", "Display role details."), ("edit", "Edit a role."), ("enable", "Enable a role."), ("disable", "Disable a role."), ("archive", "Archive a role without deleting it.")]:
    command(doc, f"career roles {name}", purpose, f"career roles {name} ROLE_ID", [("ROLE_ID", "Numeric role ID.")], [f"career roles {name} 1"], "Prompts for confirmation." if name == "archive" else None)

h(doc, "5. Search profiles and terms")
command(doc, "career search-profiles create", "Create a role search profile.", "career search-profiles create", examples=["career search-profiles create"], note="Prompts for country, location, remote preference, seniority, employment types and experience range.")
command(doc, "career search-profiles list", "List configured profiles.", "career search-profiles list", examples=["career search-profiles list"])
command(doc, "career search-profiles show", "Show profile preferences and terms.", "career search-profiles show PROFILE_ID", examples=["career search-profiles show 1"])
command(doc, "career search-profiles edit", "Edit profile preferences.", "career search-profiles edit PROFILE_ID", examples=["career search-profiles edit 1"])
command(doc, "career search-profiles terms add", "Add an alternative title, keyword, required skill or exclusion.", "career search-profiles terms add PROFILE_ID", examples=["career search-profiles terms add 1"])
command(doc, "career search-profiles terms list", "List a profile's terms.", "career search-profiles terms list PROFILE_ID", examples=["career search-profiles terms list 1"])
command(doc, "career search-profiles terms edit", "Edit a term.", "career search-profiles terms edit TERM_ID", examples=["career search-profiles terms edit 1"])
command(doc, "career search-profiles terms remove", "Remove a term.", "career search-profiles terms remove TERM_ID", examples=["career search-profiles terms remove 1"], note="Prompts for confirmation.")

h(doc, "6. Job discovery")
command(doc, "career discovery run", "Run discovery through registered providers.", "career discovery run [--country COUNTRY] [--location LOCATION]", [("--country", "Override country from active profiles."), ("--location", "Optional location override.")], ["career discovery run", "career discovery run --country GH --location Accra"], "Credentials and provider capability checks run in the service layer.")
command(doc, "career discovery latest", "Show the latest collection report.", "career discovery latest", examples=["career discovery latest"])
command(doc, "career discovery history", "List recent collection runs.", "career discovery history [--limit LIMIT]", [("--limit", "Default 20; range 1-100.")], ["career discovery history", "career discovery history --limit 50"])

h(doc, "7. Intelligence reports")
command(doc, "career intelligence market", "Show market demand, skills, technologies, roles, employers, geography and recurring problems.", "career intelligence market [--days DAYS]", [("--days", "Limit to jobs observed in the last N days.")], ["career intelligence market", "career intelligence market --days 30"])
command(doc, "career intelligence track", "Show intelligence for a configured track.", "career intelligence track TRACK_ID [--days DAYS]", [("TRACK_ID", "Numeric track ID."), ("--days", "Limit to the last N days.")], ["career intelligence track 1 --days 90"])
command(doc, "career intelligence employer", "Show an employer profile.", "career intelligence employer EMPLOYER_ID [--days DAYS]", [("EMPLOYER_ID", "Numeric employer ID."), ("--days", "Limit to the last N days.")], ["career intelligence employer 1"])
command(doc, "career intelligence problem", "Show problem evidence and context.", "career intelligence problem PROBLEM_ID", [("PROBLEM_ID", "Numeric problem ID.")], ["career intelligence problem 1"])
command(doc, "career intelligence opportunity", "Show an evidence-backed canonical-job opportunity summary.", "career intelligence opportunity JOB_ID", [("JOB_ID", "Numeric canonical-job ID.")], ["career intelligence opportunity 1"])

h(doc, "8. Portfolio reports")
command(doc, "career portfolio report", "Show portfolio artifacts, market alignment and outstanding deliverables.", "career portfolio report PLAN_ID", [("PLAN_ID", "Numeric execution-plan ID.")], ["career portfolio report 1"])
command(doc, "career portfolio readiness", "Show artifact-based readiness indicators and gaps.", "career portfolio readiness PLAN_ID", [("PLAN_ID", "Numeric execution-plan ID.")], ["career portfolio readiness 1"])

h(doc, "9. Recommended workflows")
h(doc, "Initial setup", 2)
for item in ["career status", "career db check", "career profile create", "career tracks add", "career roles add", "career search-profiles create", "career search-profiles terms add PROFILE_ID"]: bullet(doc, item)
h(doc, "Discovery and intelligence", 2)
for item in ["career discovery run --country GH --location Accra", "career discovery latest", "career discovery history", "career intelligence market --days 30", "career intelligence track TRACK_ID --days 90", "career intelligence employer EMPLOYER_ID"]: bullet(doc, item)
h(doc, "Opportunity and portfolio", 2)
for item in ["career intelligence opportunity JOB_ID", "career intelligence problem PROBLEM_ID", "career portfolio report PLAN_ID", "career portfolio readiness PLAN_ID"]: bullet(doc, item)

h(doc, "10. Troubleshooting")
table(doc, ["Symptom", "Action"], [("career is not recognized", "Run pip install -e . from career-intelligence-hub, or use the module form with PYTHONPATH=app."), ("Database connection failed", "Run career db check and verify DATABASE_URL or .env configuration."), ("No discovery runs found", "Run career discovery run first."), ("Record not found", "Use the relevant list command to find the correct numeric ID."), ("Provider skipped", "Inspect career discovery latest for missing credentials or country restrictions."), ("Activate.ps1 blocked", "Use Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass, then activate again.")], [2, 4.5])

h(doc, "11. Service-only capabilities")
p(doc, "The application also contains service-layer capabilities without dedicated CLI wrappers: recommendation generation, learning-path generation, prioritisation and selection, execution-plan creation, artifact creation and lifecycle transitions. The CLI currently exposes portfolio reporting and readiness, but not creation commands for those records.")
h(doc, "12. Quick reference")
table(doc, ["Area", "Commands"], [("Setup", "career status; career db check"), ("Tracks and roles", "career tracks list; career roles list"), ("Search", "career search-profiles list; career search-profiles terms list PROFILE_ID"), ("Discovery", "career discovery run; career discovery latest; career discovery history"), ("Intelligence", "career intelligence market; career intelligence track TRACK_ID"), ("Portfolio", "career portfolio report PLAN_ID; career portfolio readiness PLAN_ID")], [1.8, 4.7])

doc.save(OUT)
print(OUT)
