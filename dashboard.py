import sys
import html
import webbrowser
from pathlib import Path

from inventory import collect
from checks import review
from render import review_notes


def safe(value):
    return html.escape(str(value))


def status(value):
    return (
        '<span class="good">Found</span>'
        if value else
        '<span class="bad">Missing</span>'
    )


def make_list(items):
    if not items:
        return "<li>None detected</li>"
    return "".join(f"<li>{safe(x)}</li>" for x in items)


def generate_dashboard(findings):

    inventory = findings.inventory
    basics = findings.root_checks
    sizes = findings.size_checks
    env = findings.env_checks
    tests = findings.test_checks

    files = inventory.files
    folders = [x for x in inventory.entries if x.directory]

    total_files = len(files)
    total_folders = len(folders)
    warnings = (
        len(sizes.over_limit)
        + len(sizes.empty)
        + len(inventory.problems)
        + (basics.count < 3)
    )

    score = max(0, 100 - (
        (3 - basics.count) * 10
        + len(sizes.over_limit) * 5
        + len(sizes.empty) * 2
        + len(inventory.problems) * 10
    ))

    notes = review_notes(findings)

    checks = [
        ("README", basics.readme),
        ("LICENSE", basics.license),
        (".gitignore", basics.gitignore),
    ]

    check_rows = "".join(
        f"<tr><td>{name}</td><td>{status(path)}</td></tr>"
        for name, path in checks
    )

    env_paths = (
        env.both + env.committed_only + env.on_disk_only
    )

    return f"""
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Repo Health Checker</title>

<style>
* {{
    box-sizing: border-box;
}}

body {{
    margin: 0;
    padding: 30px;
    font-family: Arial, sans-serif;
    background: #f1f5f9;
    color: #1e293b;
}}

.container {{
    max-width: 1100px;
    margin: auto;
}}

header {{
    background: #172554;
    color: white;
    padding: 30px;
    border-radius: 14px;
    margin-bottom: 25px;
}}

header h1 {{
    margin: 0 0 10px;
}}

.cards {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
    gap: 18px;
    margin-bottom: 25px;
}}

.card {{
    background: white;
    padding: 22px;
    border-radius: 12px;
    box-shadow: 0 3px 12px #0000000d;
}}

.card h2 {{
    font-size: 30px;
    margin: 10px 0;
    color: #2563eb;
}}

section {{
    background: white;
    padding: 25px;
    border-radius: 12px;
    margin-bottom: 22px;
    box-shadow: 0 3px 12px #0000000d;
    overflow-wrap: anywhere;
}}

h2 {{
    margin-top: 0;
}}

table {{
    width: 100%;
    border-collapse: collapse;
}}

td, th {{
    padding: 13px;
    border-bottom: 1px solid #e2e8f0;
    text-align: left;
}}

.good {{
    color: #15803d;
    font-weight: bold;
}}

.bad {{
    color: #dc2626;
    font-weight: bold;
}}

ul {{
    line-height: 2;
    padding-left: 22px;
}}

.progress {{
    background: #e2e8f0;
    height: 12px;
    border-radius: 10px;
    overflow: hidden;
}}

.bar {{
    background: #2563eb;
    height: 100%;
    width: {score}%;
}}

footer {{
    text-align: center;
    color: #64748b;
    padding: 20px;
}}

@media(max-width:600px) {{
    body {{ padding: 12px; }}
    header, section {{ padding: 18px; }}
}}
</style>
</head>

<body>
<div class="container">

<header>
    <h1>Repository Health Checker</h1>
    <p>Project: {safe(inventory.root.name)}</p>
    <p>Automated Repository Analysis Report</p>
</header>

<div class="cards">

<div class="card">
    <p>Estimated Health Score</p>
    <h2>{score}/100</h2>
    <div class="progress">
        <div class="bar"></div>
    </div>
</div>

<div class="card">
    <p>Total Files</p>
    <h2>{total_files}</h2>
</div>

<div class="card">
    <p>Total Folders</p>
    <h2>{total_folders}</h2>
</div>

<div class="card">
    <p>Warnings</p>
    <h2>{warnings}</h2>
</div>

</div>

<section>
<h2>Repository Documentation</h2>
<table>
<tr><th>File</th><th>Status</th></tr>
{check_rows}
</table>
</section>

<section>
<h2>File Analysis</h2>
<ul>
<li>Files checked: {sizes.candidates}</li>
<li>Regular files: {sizes.regular_count}</li>
<li>Largest file: {sizes.largest:,} bytes</li>
<li>Total file size: {sizes.on_disk:,} bytes</li>
<li>Oversized files: {len(sizes.over_limit)}</li>
<li>Empty files: {len(sizes.empty)}</li>
</ul>
</section>

<section>
<h2>Oversized Files</h2>
<ul>{make_list(
    [x.relative.as_posix() for x in sizes.over_limit]
)}</ul>
</section>

<section>
<h2>Empty Files</h2>
<ul>{make_list(
    [x.relative.as_posix() for x in sizes.empty]
)}</ul>
</section>

<section>
<h2>Test Detection</h2>
<p>Possible test locations: {len(tests.found)}</p>
<ul>{make_list(
    [x.as_posix() for x in tests.found]
)}</ul>
<p>Note: Tests are detected by their locations, not executed.</p>
</section>

<section>
<h2>Environment Files</h2>
<p>Git information available: {env.revision.available}</p>
<ul>{make_list(
    [x.as_posix() for x in env_paths]
)}</ul>
<p>Only file paths are checked. File contents are not read.</p>
</section>

<section>
<h2>Review Priorities</h2>
<ul>{make_list(notes[1:])}</ul>
</section>

<section>
<h2>Scan Coverage</h2>
<ul>
<li>Folders opened: {inventory.folders_read}</li>
<li>Skipped folders: {len(inventory.ignored_folders)}</li>
<li>Skipped links: {len(inventory.skipped_links)}</li>
<li>Skipped special entries: {len(inventory.skipped_special)}</li>
<li>Read problems: {len(inventory.problems)}</li>
</ul>
</section>

<footer>
Repository Health Checker | Generated using Python
</footer>

</div>
</body>
</html>
"""


def main():
    if len(sys.argv) < 2:
        print("Usage: python dashboard.py <project-folder>")
        return

    folder = Path(sys.argv[1]).resolve()

    if not folder.is_dir():
        print("Error: Invalid project folder.")
        return

    try:
        inventory = collect(folder)
        findings = review(inventory)

        report = generate_dashboard(findings)

        output = Path.cwd() / "repo_health_report.html"
        output.write_text(report, encoding="utf-8")

        print("Dashboard generated successfully!")
        print(f"Report location: {output}")

        webbrowser.open(output.as_uri())

    except OSError as exc:
        print(f"Error: {exc}")


if __name__ == "__main__":
    main()
