"""Check the ground-truth files in jingbao-textGT for problems the schema (ecpo.rng) cannot see.

Usage (from the repository root): python3 tools/check_gt.py

Errors (exit code 1):
  - a file in jingbao-textGT that is not an .xml file (e.g. an .xml.bak backup)
  - an .xml file whose name does not follow jb_<issue>_<YYYY-MM-DD>_<pages>.xml
Warnings (shown as GitHub annotations, exit code 0):
  - xml:id of <fold> differs from the file name ("+" in the name is "to" in the id)
  - the same itemid used for the same type in more than one place
"""
import collections
import pathlib
import re
import sys

ROOT = pathlib.Path("jingbao-textGT")
NAME = re.compile(r"jb_\d{4}_\d{4}-\d{2}-\d{2}_\d{4}\+\d{4}\.xml")


def main():
    errors, warnings = 0, 0
    item_places = collections.defaultdict(list)
    files = sorted(p for p in ROOT.rglob("*") if p.is_file())
    for path in files:
        if not NAME.fullmatch(path.name):
            print(f"::error file={path.as_posix()}::unexpected file in jingbao-textGT "
                  f"(expected jb_<issue>_<date>_<pages>.xml)")
            errors += 1
            continue
        text = path.read_text(encoding="utf-8")
        fold = re.search(r"<fold\b[^>]*?xml:id=\"([^\"]*)\"", text)
        expected = path.name[:-4].replace("+", "to")
        if not fold or fold.group(1) != expected:
            found = fold.group(1) if fold else "none"
            print(f"::warning file={path.as_posix()}::xml:id of <fold> is {found}, "
                  f"file name suggests {expected}")
            warnings += 1
        for div in re.finditer(r"<div\b([^>]*)>", text):
            kind = re.search(r'type="(article|advert|image)"', div.group(1))
            item = re.search(r'itemid="(\d+)"', div.group(1))
            if kind and item:
                item_places[(kind.group(1), item.group(1))].append(path.name)
    for (kind, item), places in sorted(item_places.items()):
        if len(places) > 1:
            print(f"::warning::itemid {item} ({kind}) is used {len(places)} times: "
                  + ", ".join(sorted(set(places))))
            warnings += 1
    print(f"{len(files)} files checked, {errors} errors, {warnings} warnings")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
