
from pathlib import Path
from html import escape
import webbrowser


def generate_html(findings, output_file="repo_health_report.html"):
    root = findings.inventory.root
    name = escape(root.name or str(root))

    checks = findings.root_checks
    sizes = findings.size_checks
    env = findings.env_checks
    tests = findings.test_checks
    inventory = findings.inventory

    def status(value):
        return "Found" if value else "Missing"

    def file_list(items):
        if not items:
            return "<li>None</li>"
        return "".join(
            f"<li>{escape(str(item.relative))}</li>"
            for item in items
        )

    root_rows = f"""
    <tr><td>README</td><td>{status(checks.readme)}</td></tr>
    <tr><td>LICENSE</td><td>{status(checks.license)}</td></tr>
    <tr><td>.gitignore</td><td>{status(checks.gitignore)}</td></tr>
    """

    committed = len(env.revision.env_paths) if env.revision.available else "N/A"

    warnings = []

    if env.revision.available and (env.both or env.committed_only):
        warnings.append("HIGH: .env file detected in Git HEAD.")

    if inventory.problems:
        warnings.append("HIGH: Some files could not be read.")

    if not checks.readme:
        warnings.append("MEDIUM: README is missing.")

    if not checks.gitignore:
        warnings.append("MEDIUM: .gitignore is missing.")

    if sizes.over_limit:
        warnings.append("MEDIUM: Large files exceeding 1 MiB found.")

    if not checks.license:
        warnings.append("LOW: License file is missing.")

    if sizes.empty:
        warnings.append("LOW: Empty files detected.")

    if not env.revision.available and env.on_disk_only:
        warnings.append("MEDIUM: Check whether .env files are excluded from Git.")

    warning_html = "".join(
        f"<li>{escape(warning)}</li>" for warning in warnings
    ) or "<li>No major findings to highlight.</li>"

    html = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Repo Health Dashboard</title>
    <style>
        * {{ box-sizing: border-box; }}
        body {{
            margin: 0;
            font-family: Arial, sans-serif;
            background: #f1f5f9;
            color: #172033;
        }}
        header {{
            background: #111827;
            color: white;
            padding: 28px 6%;
        }}
        header p {{ color: #cbd5e1; }}
        main {{
            max-width: 1100px;
            margin: 30px auto;
            padding: 0 20px;
        }}
        .cards {{
            display: grid;
            grid-template-columns: repeat(auto-fit,minmax(190px,1fr));
            gap: 16px;
        }}
        .card, .panel {{
            background: white;
            padding: 22px;
            border-radius: 12px;
            margin-bottom: 20px;
            box-shadow: 0 3px 12px #0000000b;
        }}
        .card h2 {{
            font-size: 30px;
            margin: 10px 0;
            color: #2563eb;
        }}
        h3 {{ margin-top: 0; }}
        table {{
            width: 100%;
            border-collapse: collapse;
        }}
        td, th {{
            padding: 13px;
            text-align: left;
            border-bottom: 1px solid #e5e7eb;
        }}
        .good {{ color: #15803d; font-weight: bold; }}
        .bad {{ color: #dc2626; font-weight: bold; }}
        li {{ margin: 10px 0; overflow-wrap: anywhere; }}
        button {{
            background: #2563eb;
            color: white;
            padding: 12px 20px;
            border: 0;
            border-radius: 7px;
            cursor: pointer;
        }}
        @media print {{
            button {{ display: none; }}
        }}
    </style>
    </head>
    <body>

    <header>
        <h1>Repository Health Dashboard</h1>
        <p>Project: {name}</p>
        <p>Automated repository analysis report</p>
    </header>

    <main>
        <section class="cards">
            <div class="card">
                <p>Total Files</p>
                <h2>{sizes.regular_count}</h2>
            </div>
            <div class="card">
                <p>Root Files</p>
                <h2>{checks.count}/3</h2>
            </div>
            <div class="card">
                <p>Oversized Files</p>
                <h2>{len(sizes.over_limit)}</h2>
            </div>
            <div class="card">
                <p>Empty Files</p>
                <h2>{len(sizes.empty)}</h2>
            </div>
            <div class="card">
                <p>Test Locations</p>
                <h2>{len(tests.found)}</h2>
            </div>
            <div class="card">
                <p>Scan Problems</p>
                <h2>{len(inventory.problems)}</h2>
            </div>
        </section>

        <section class="panel">
            <h3>Root File Analysis</h3>
            <table>
                <tr><th>File</th><th>Status</th></tr>
                {root_rows}
            </table>
        </section>

        <section class="panel">
            <h3>Review Priorities</h3>
            <ul>{warning_html}</ul>
        </section>

        <section class="panel">
            <h3>Oversized Files (Above 1 MiB)</h3>
            <ul>{file_list(sizes.over_limit)}</ul>
        </section>

        <section class="panel">
            <h3>Empty Files</h3>
            <ul>{file_list(sizes.empty)}</ul>
        </section>

        <section class="panel">
            <h3>Detected Test Locations</h3>
            <ul>
                {"".join(f"<li>{escape(str(p))}</li>" for p in tests.found)
                 or "<li>No recognized test locations found.</li>"}
            </ul>
            <p>Note: Tests are detected, not executed.</p>
        </section>

        <section class="panel">
            <h3>Environment Files</h3>
            <p>Committed .env files: {committed}</p>
            <p>Git status: {escape(env.revision.note or "Available")}</p>
            <p>Files committed and on disk: {len(env.both)}</p>
            <p>Committed but absent locally: {len(env.committed_only)}</p>
            <p>Present on disk only: {len(env.on_disk_only)}</p>
            <p>File contents are never displayed.</p>
        </section>

        <section class="panel">
            <h3>Scan Coverage</h3>
            <p>Folders opened: {inventory.folders_read}</p>
            <p>Skipped folders: {len(inventory.ignored_folders)}</p>
            <p>Skipped links: {len(inventory.skipped_links)}</p>
            <p>Read problems: {len(inventory.problems)}</p>
        </section>

        <button onclick="window.print()">Print / Save as PDF</button>
    </main>
    </body>
    </html>
    """

    output = Path(output_file).resolve()
    output.write_text(html, encoding="utf-8")

    print(f"HTML Dashboard generated: {output}")
    webbrowser.open(output.as_uri())
