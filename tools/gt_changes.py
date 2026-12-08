"""List ECPO items whose text changed in jingbao-textGT between two commits (Markdown to stdout).

Usage: python tools/gt_changes.py <base> <head>
Prints nothing if no item changed. Text rules come from gt_extract.py (ECPO-vm-17).
Map labels: in a <p> introduced by a "<!-- Map labels ... -->" comment, the comment after each
<lb/> gives the English name and optional remarks, separated by ";". "uncertain" is not carried over.
"""
import re
import subprocess
import sys

from gt_extract import items_of, process_item

FIELD = {"article": "article", "advert": "advertisement", "image": "image"}
EMPTY = ("", [], [])


def git(*args):
    return subprocess.run(["git", "-c", "core.quotepath=false", *args], check=True,
                          capture_output=True).stdout.decode("utf-8")


def english(inner):
    """Return (English lines, remarks) for the map labels in one item."""
    lines, remarks, not_labelled = [], [], []
    for block_ in re.findall(r"<!-- Map labels.*?</p>", inner, re.S):
        for comment in re.findall(r"<lb\s*/>[ \t]*<!--(.*?)-->", block_, re.S):
            name, *extras = [part.strip() for part in comment.split(";")]
            aside = re.search(r"\s*\((Chinese [^)]*)\)", name)
            if aside:
                name = name.replace(aside.group(0), "")
                remarks.append(f"{name}: {aside.group(1)}")
            lines.append(name)
            for extra in extras:
                if extra == "not labelled in Horrabin":
                    not_labelled.append(name)
                elif extra != "uncertain":
                    remarks.append(f"{name}: {extra.split(', possibly')[0]}")
    if not_labelled:
        remarks.append("Not labelled in Horrabin (translated from the Chinese): " + ", ".join(not_labelled))
    return lines, remarks


def items(commit, path):
    """{(type, itemid): (text, English lines, remarks)}"""
    if not path:
        return {}
    xml = git("show", f"{commit}:{path}")
    xml = xml[xml.find("<fold"):]
    result = {}
    for kind, item_id, inner in items_of(xml):
        text = process_item(inner, None)["text"].replace("\r\n", "\n")
        lines, remarks = english(inner)
        key = (kind, item_id)
        old = result.get(key, EMPTY)
        result[key] = ("\n".join(t for t in (old[0], text) if t), old[1] + lines, old[2] + remarks)
    return result


def changes(base, head):
    out = git("diff", "--name-status", "-M", base, head, "--", "jingbao-textGT")
    for line in out.splitlines():
        status, *paths = line.split("\t")
        old_path = None if status == "A" else paths[0]
        new_path = None if status == "D" else paths[-1]
        if not (new_path or old_path).endswith(".xml"):
            continue
        old, new = items(base, old_path), items(head, new_path)
        for key in sorted(set(old) | set(new), key=lambda k: (k[0], k[1])):
            before, after = old.get(key, EMPTY), new.get(key, EMPTY)
            if before != after:
                yield new_path or old_path, key, before, after


def block(text):
    return "~~~text\n" + (text or "(empty)") + "\n~~~"


def main(base, head):
    found = list(changes(base, head))
    if not found:
        return
    print(f"Ground truth changed ({base[:7]}..{head[:7]}). Please update these entries in ECPO.")
    print("An existing translation may no longer match; check it too.\n")
    for path, (kind, item_id), old, new in found:
        print(f"## [ ] {FIELD[kind]} {item_id}\n")
        print(f"File: `{path}`\n")
        if old[0] != new[0]:
            print("**Old**\n\n" + block(old[0]) + "\n\n**New**\n\n" + block(new[0]) + "\n")
        else:
            print("Chinese text unchanged.\n")
        if old[1] != new[1]:
            print("**English (translation field)**\n\n" + block("\n".join(new[1])) + "\n")
        if old[2] != new[2]:
            print("**Remarks for the image notes**\n\n" + block("\n".join(new[2])) + "\n")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(*sys.argv[1:3])
