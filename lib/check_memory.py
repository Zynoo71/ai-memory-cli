"""Find problems in a memory repo that a script can detect.

Usage: check_memory.py REPO_DIR
Prints one problem per line and exits 1, or exits 0 if there are none.
"""
import datetime
import difflib
import re
import sys
from pathlib import Path

JOURNAL_MAX_DAYS = 30
SIMILARITY = 0.8
MIN_COMPARED_LENGTH = 15

DATE = re.compile(r"\[(\d{4}-\d\d-\d\d)\]")
LABEL = re.compile(r"- \*\*(.+?)\*\*")
ROUTE = re.compile(r"topics/([A-Za-z0-9._-]+\.md)")
LOCAL_PATH = re.compile(r"/(?:Users|home)/[A-Za-z0-9._-]+")
REPO_NAME = re.compile(r"github\.com/[\w.-]+/[\w-]+|`(?!origin/)[\w-]+/[\w-]+`", re.ASCII)


def read_rules(path):
    """Yield (line number, text, date) for each top-level bullet. A date on the section heading counts."""
    heading_date = None
    for number, line in enumerate(path.read_text(encoding="utf-8").split("\n"), 1):
        found = DATE.search(line)
        if line.startswith("## "):
            heading_date = found and found.group(1)
        elif line.startswith("- "):
            yield number, line, found.group(1) if found else heading_date


def plain_text(rule):
    return DATE.sub("", rule[2:]).replace("**", "").strip()


def find_problems(repo, today):
    problems = []
    topics = sorted((repo / "topics").glob("*.md"))
    journals = sorted((repo / "journal").glob("*.md"))

    routed = set(ROUTE.findall((repo / "CORE.md").read_text(encoding="utf-8")))
    existing = {p.name for p in topics}
    for name in sorted(existing - routed):
        problems.append(f"topics/{name}: CORE.md never says when to load this file")
    for name in sorted(routed - existing):
        problems.append(f"CORE.md: points to topics/{name}, which does not exist")

    seen = []  # (location, plain text, label) of every earlier rule
    for path in topics + journals:
        in_journal = path in journals
        for number, line, date in read_rules(path):
            where = f"{path.parent.name}/{path.name}:{number}"
            if date is None:
                problems.append(f"{where}: no [YYYY-MM-DD] on the line or its heading")
            elif in_journal and (today - datetime.date.fromisoformat(date)).days > JOURNAL_MAX_DAYS:
                problems.append(f"{where}: older than {JOURNAL_MAX_DAYS} days, move it to a topic or delete it")
            if not in_journal:
                for found in (LOCAL_PATH.search(line), REPO_NAME.search(line)):
                    if found:
                        problems.append(f"{where}: {found.group(0).strip('`')} only makes sense on one machine or project")

            text = plain_text(line)
            label = LABEL.match(line)
            label = label and label.group(1)
            for other_where, other_text, other_label in seen:
                if (label and label == other_label) or is_similar(text, other_text):
                    problems.append(f"{where}: looks like a duplicate of {other_where}")
                    break
            seen.append((where, text, label))
    return problems


def is_similar(a, b):
    if min(len(a), len(b)) < MIN_COMPARED_LENGTH:
        return False
    matcher = difflib.SequenceMatcher(None, a, b, autojunk=False)
    return matcher.quick_ratio() >= SIMILARITY and matcher.ratio() >= SIMILARITY


if __name__ == "__main__":
    found_problems = find_problems(Path(sys.argv[1]), datetime.date.today())
    for problem in found_problems:
        print(problem)
    sys.exit(1 if found_problems else 0)
