from pathlib import Path

from checks import Findings


DETAIL_LIMIT = 10


def display(path):
    text = path.as_posix()
    return "".join(
        char if char.isprintable() else ascii(char)[1:-1]
        for char in text
    )


def row(title, value):
    return f"  {title:<24} {value}"


def group(title, items, formatter, full):
    if not items:
        return [row(title, "none")]

    lines = [row(title, f"{len(items):,}")]
    visible = items if full else items[:DETAIL_LIMIT]
    for item in visible:
        lines.append(f"    {formatter(item)}")
    remaining = len(items) - len(visible)
    if remaining:
        lines.append(f"    ... and {remaining:,} more (use --full)")
    return lines


def document(path):
    if path is None:
        return "missing"
    return f"found ({display(path)})"


def basic_rows(checks):
    return [
        "Root files",
        row("README", document(checks.readme)),
        row("License", document(checks.license)),
        row(".gitignore", document(checks.gitignore)),
    ]


def file_details(item):
    return f"{display(item.relative)} ({item.length:,} bytes)"


def sizes_rows(checks, full):
    lines = [
        "File sizes",
        row("Entries checked", f"{checks.candidates:,}"),
        row("Largest entry", f"{checks.largest:,} bytes"),
        row("Regular files found", f"{checks.regular_count:,}"),
        row("Regular file bytes", f"{checks.on_disk:,}"),
    ]
    lines.extend(group("Over 1 MiB", checks.over_limit, file_details, full))
    lines.extend(
        group(
            "Empty files",
            checks.empty,
            lambda item: display(item.relative),
            full,
        )
    )
    return lines

def test_rows(checks, inventory, full):
    lines = ["Test detection"]

    if checks.found:
        lines.append(row("Tests found", f"{len(checks.found):,}"))

        visible = checks.found if full else checks.found[:DETAIL_LIMIT]

        for path in visible:
            lines.append(f"    {display(path)}")

        remaining = len(checks.found) - len(visible)

        if remaining:
            lines.append(f"    ... and {remaining:,} more (use --full)")

        lines.append(
            "  Note: Presence detected; tests were not executed."
        )

    elif inventory.problems or inventory.ignored_folders or inventory.skipped_links:
        lines.append(row("Test files", "Not found in scanned entries"))
        lines.append(
            "  Note: Scan was incomplete; test presence is uncertain."
        )

    else:
        lines.append(row("Test files", "None detected"))
        lines.append(
            "  Note: This does not prove the project has no tests."
        )

    return lines
def env_rows(env, full):
    lines = ["Environment files"]
    if env.revision.available:
        lines.extend(group("Committed and on disk", env.both, display, full))
        lines.extend(group("Committed; absent locally", env.committed_only, display, full))
        lines.extend(group("On disk only", env.on_disk_only, display, full))
    else:
        lines.append(f"  {env.revision.note}")
        lines.extend(group(".env on disk", env.on_disk_only, display, full))
    return lines


def problem_notes(problem):
    return f"{display(problem.relative)}: {problem.operation} ({problem.reason})"


def coverage_rows(inventory, full):
    lines = [
        "Scan coverage",
        row("Folders opened", f"{inventory.folders_read:,}"),
    ]
    rows = (
        ("Skipped folders", inventory.ignored_folders, display),
        ("Skipped links", inventory.skipped_links, display),
        ("Skipped special entries", inventory.skipped_special, display),
        ("Read problems", inventory.problems, problem_notes),
    )
    for title, items, formatter in rows:
        lines.extend(group(title, items, formatter, full))
    return lines


def summary(findings):
    basics = findings.root_checks
    sizes = findings.size_checks
    env = findings.env_checks
    committed = len(env.revision.env_paths)
    versions = f"{committed:,} committed .env" if env.revision.available else "HEAD unavailable"
    return (
        f"Summary: {basics.count}/3 root files, "
        f"{len(sizes.over_limit):,} oversized, {len(sizes.empty):,} empty, "
        f"{versions}, {len(findings.inventory.problems):,} read problems"
    )


def review_notes(findings):
    notes = []

    env = findings.env_checks
    inventory = findings.inventory
    basics = findings.root_checks
    sizes = findings.size_checks
    tests = findings.test_checks

    # HIGH priority: .env files tracked by Git
    if env.revision.available:
        committed = env.both + env.committed_only

        if committed:
            paths = ", ".join(display(path) for path in committed)
            notes.append(
                f"HIGH: .env paths found in Git HEAD: {paths}. "
                "Review them carefully; file contents were not read."
            )

    # HIGH priority: files or folders that could not be read
    if inventory.problems:
        notes.append(
            f"HIGH: {len(inventory.problems)} read problem(s) found. "
            "The scan may be incomplete."
        )

    # MEDIUM priority: missing setup documentation
    if basics.readme is None:
        notes.append(
            "MEDIUM: README missing at project root. "
            "Check how the project is set up."
        )

    # MEDIUM priority: missing Git ignore file
    if basics.gitignore is None:
        notes.append(
            "MEDIUM: .gitignore missing at project root. "
            "Check which files should be excluded from Git."
        )

    # MEDIUM priority: large files
    if sizes.over_limit:
        notes.append(
            f"MEDIUM: {len(sizes.over_limit)} file(s) exceed 1 MiB. "
            "Review whether they belong in the repository."
        )

    # LOW priority: missing license
    if basics.license is None:
        notes.append(
            "LOW: License file missing at project root. "
            "Ask the team about the project's license."
        )

    # LOW priority: empty files
    if sizes.empty:
        notes.append(
            f"LOW: {len(sizes.empty)} empty file(s) found. "
            "Check whether they are intentional."
        )

    # Additional environment-file warning when Git is unavailable
    if not env.revision.available and env.on_disk_only:
        notes.append(
            "MEDIUM: .env file(s) found on disk, but Git tracking "
            "could not be checked. Verify that they are excluded from Git."
        )

    # Test detection note
    if tests.found:
        notes.append(
            f"INFO: {len(tests.found)} possible test location(s) found. "
            "Tests were not executed."
        )
    elif inventory.problems or inventory.skipped_links:
        notes.append(
            "INFO: Test detection is uncertain because the scan "
            "was incomplete."
        )
    else:
        notes.append(
            "INFO: No recognized test locations detected. "
            "This does not prove the project has no tests."
        )

    if not notes:
        return ["Review priorities", "  No findings to highlight."]

    return ["Review priorities"] + [
        "  " + note for note in notes
    ]

def report_text(findings: Findings, full=False):
    root = findings.inventory.root
    name = display(Path(root.name)) if root.name else display(root)
    title = f"Repo health for {name}"
    sections = [
    [title],
    review_notes(findings),
    basic_rows(findings.root_checks),
    sizes_rows(findings.size_checks, full),
    test_rows(
        findings.test_checks,
        findings.inventory,
        full,
    ),
    env_rows(findings.env_checks, full),
    coverage_rows(findings.inventory, full),
    [summary(findings)],
]
    # TODO: I'd rather put the short review notes at the beginning.
    return "\n\n".join("\n".join(section) for section in sections)
