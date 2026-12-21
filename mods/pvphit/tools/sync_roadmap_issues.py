#!/usr/bin/env python3
"""Sync the Kiln Directorate asset roadmap (roadmap_issues.json) to GitHub.

Creates missing labels, milestones and issues, and links issues as sub-issues
of their parents. Idempotent: issues are matched by a <!-- kiln-roadmap:KEY -->
marker in the body, labels and milestones by name. Existing issues are never
edited. Default is a dry run; pass --apply to make changes.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

SPEC = Path(__file__).with_name("roadmap_issues.json")
STEPS = [
    ("R", "Role, name and values accepted by the owner"),
    ("S", "Static design accepted (native-size boards)"),
    ("A", "Animation accepted (native GIFs, reviewer passes)"),
    ("P", "Packed: runtime sheets, icon, sequences validated"),
    ("G", "Gameplay: rules, weapons, strings, voices, sounds wired; lab passes"),
    ("T", "Playtest sign-off by the owner"),
]
RULES = (
    "- The owner sets the name, role and values; the role above is a *proposal* until step R.\n"
    "- Original art and names only, in the existing Kiln look.\n"
    "- New tools import accepted tools unchanged; changes to reviewed tools go through "
    "`tools/tool-revisions.json`."
)


def gh(args, data=None):
    cmd = ["gh", "api"] + args
    if data is not None:
        cmd += ["--input", "-"]
    r = subprocess.run(cmd, input=json.dumps(data) if data is not None else None,
                       capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"gh api {' '.join(args)} failed:\n{r.stderr}")
    return json.loads(r.stdout) if r.stdout.strip() else None


def gh_list(path):
    out = subprocess.run(["gh", "api", "--paginate", "--slurp", path],
                         capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"gh api {path} failed:\n{out.stderr}")
    return [item for page in json.loads(out.stdout) for item in page]


def marker(key):
    return f"<!-- kiln-roadmap:{key} -->"


def body(spec, issue):
    lines = [marker(issue["key"]), "", "## Role", "", issue["role"], ""]
    if issue.get("pipeline", True):
        done = set(issue.get("done_steps", []))
        lines += ["## Pipeline", ""]
        lines += [f"- [{'x' if k in done else ' '}] **{k}** {t}" for k, t in STEPS]
        lines += [""]
    if issue.get("checklist"):
        done = set(issue.get("done", []))
        lines += ["## Checklist", ""]
        lines += [f"- [{'x' if i in done else ' '}] {c}" for i, c in enumerate(issue["checklist"])]
        lines += [""]
    lines += ["## Rules", "", RULES, "",
              f"Roadmap: [`{spec['roadmap']}`](https://github.com/{spec['repo']}/blob/"
              f"{spec['branch']}/{spec['roadmap']})"]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apply", action="store_true", help="make the changes (default: dry run)")
    a = ap.parse_args()
    spec = json.loads(SPEC.read_text())
    repo = f"repos/{spec['repo']}"
    mode = "APPLY" if a.apply else "DRY RUN"
    counts = {"labels": 0, "milestones": 0, "issues": 0, "links": 0}

    have_labels = {l["name"] for l in gh_list(f"{repo}/labels")}
    for l in spec["labels"]:
        if l["name"] not in have_labels:
            counts["labels"] += 1
            print(f"[{mode}] create label {l['name']}")
            if a.apply:
                gh([f"{repo}/labels", "-X", "POST"], l)

    have_ms = {m["title"]: m["number"] for m in gh_list(f"{repo}/milestones?state=all")}
    ms = {}
    for m in spec["milestones"]:
        if m["title"] in have_ms:
            ms[m["key"]] = have_ms[m["title"]]
            continue
        counts["milestones"] += 1
        print(f"[{mode}] create milestone {m['title']}")
        ms[m["key"]] = gh([f"{repo}/milestones", "-X", "POST"],
                          {"title": m["title"], "description": m["description"]})["number"] if a.apply else None

    existing = {}
    for i in gh_list(f"{repo}/issues?state=all&per_page=100"):
        for issue in spec["issues"]:
            if marker(issue["key"]) in (i.get("body") or ""):
                existing[issue["key"]] = (i["number"], i["id"])

    nums = dict(existing)
    for issue in spec["issues"]:
        if issue["key"] in existing:
            continue
        counts["issues"] += 1
        ms_title = next(m["title"] for m in spec["milestones"] if m["key"] == issue["milestone"])
        print(f"[{mode}] create issue {issue['title']!r}  [{ms_title}] labels={issue['labels']}")
        if a.apply:
            r = gh([f"{repo}/issues", "-X", "POST"], {
                "title": issue["title"], "body": body(spec, issue),
                "milestone": ms[issue["milestone"]], "labels": issue["labels"]})
            nums[issue["key"]] = (r["number"], r["id"])
            print(f"    -> #{r['number']}")

    children_cache = {}
    for issue in spec["issues"]:
        parent = issue.get("parent")
        if parent is None:
            continue
        pnum = nums.get(parent, (None,))[0] if isinstance(parent, str) else parent
        child = nums.get(issue["key"])
        plabel = f"#{pnum}" if pnum else f"<{parent}>"
        if pnum and child:
            if pnum not in children_cache:
                children_cache[pnum] = {c["id"] for c in gh_list(f"{repo}/issues/{pnum}/sub_issues")}
            if child[1] in children_cache[pnum]:
                continue
        counts["links"] += 1
        print(f"[{mode}] link {issue['key']} as sub-issue of {plabel}")
        if a.apply:
            gh([f"{repo}/issues/{pnum}/sub_issues", "-X", "POST"], {"sub_issue_id": child[1]})

    print(f"\n{mode}: {counts['labels']} labels, {counts['milestones']} milestones, "
          f"{counts['issues']} issues, {counts['links']} sub-issue links")


if __name__ == "__main__":
    main()
