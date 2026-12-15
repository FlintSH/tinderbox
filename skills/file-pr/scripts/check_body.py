"""Offline checks for the standard Markdown body. No network or provider calls."""
import argparse
import re
from urllib.parse import urlsplit
from ipaddress import ip_address
from pathlib import Path


def review_link(url):
    try:
        link = urlsplit(url)
        host = (link.hostname or "").rstrip(".")
        if not host or link.username is not None or "." not in host:
            return False
        if any(host == name or host.endswith("." + name)
               for name in ("localhost", "local", "invalid", "test", "example.org", "example.com", "example.net")):
            return False
        try:
            return ip_address(host).is_global
        except ValueError:
            return True
    except ValueError:
        return False


def validate(body, ui=False):
    errors = []
    if re.search(r"{{|}}|\b(?:TODO|TBD|FIXME)\b", body):
        errors.append("Replace the template placeholders.")
    text = re.sub(r"<!--.*?-->", "", body, flags=re.S).strip()
    if text.count("<details>") != text.count("</details>"):
        errors.append("Close the reproduction details.")
    visible = re.sub(r"<details>.*?</details>", "", text, flags=re.S)
    # Ignore headings inside code examples, but retain their contents for length.
    sections = re.sub(r"(?ms)^(```|~~~).*?^\1[ \t]*$", "CODE", visible)
    parts = re.split(r"(?m)^## (Demo|Verification)[ \t]*$", sections)
    if len(parts) != 5 or parts[1::2] != ["Demo", "Verification"]:
        return errors + ["Use ## Demo then ## Verification exactly once."]
    header, demo, checks = (parts[i].strip() for i in (0, 2, 4))
    rows = header.splitlines()
    if (len(rows) != 5 or not re.fullmatch(r"\| *Review *\| *Summary *\|", rows[0])
            or not re.fullmatch(r"\| *:?-{3,}:? *\| *:?-{3,}:? *\|", rows[1])):
        errors.append("Start with the five-line Review | Summary table.")
    else:
        for name, row in zip(("What", "Why", "How"), rows[2:]):
            cells = [s.strip() for s in re.split(r"(?<!\\)\|", row.strip())]
            if (len(cells) != 4 or cells[0] or cells[3] or cells[1] != f"**{name}**"
                    or not cells[2] or len(cells[2].split()) > 30):
                errors.append(f"Use one short **{name}** row (1–30 words).")
    if not demo or demo.lower() in {"none", "n/a", "na", "-"}:
        errors.append("Include a concrete demo or example.")
    if ui:
        links = re.findall(r"(?:\[[^\]\n]+\]\(|^)(https://[^\s)]+)", demo, re.M)
        if not links or not all(review_link(url) for url in links):
            errors.append("Use real reviewer-accessible HTTPS demo links, never sample or local URLs.")
    tasks = [line for line in checks.splitlines() if line.startswith("- ")]
    item = r"- \[[ xX]\] \*\*[^*\n]+\*\* · \S.*"
    if not tasks or not checks.startswith("- ") or any(not re.fullmatch(item, t) for t in tasks):
        errors.append("Use - [x] **Check** · Outcome or - [ ] **Check** · Reason.")
    prose = re.sub(r"\]\([^)]+\)", "]", visible)
    if len(re.findall(r"\b[\w'-]+\b", prose)) > 150:
        errors.append("Reduce the visible body to 150 words or fewer.")
    return errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("body", type=Path)
    parser.add_argument("--ui", action="store_true")
    args = parser.parse_args()
    issues = validate(args.body.read_text(encoding="utf-8"), args.ui)
    if issues:
        parser.exit(1, "\n".join(issues) + "\n")
    print("PR format A passed. Verify the claims and open the evidence separately.")
