# Report ground-truth changes for ECPO

On every push to `master` that touches `jingbao-textGT`, the workflow `gt-ecpo-update.yml` opens an issue listing the changed entries (article, advertisement, image) with old and new text. For map labels it also lists the English names and remarks from the XML comments ("uncertain" is left out). Nothing is written to the ECPO database.

Run locally: `python tools/gt_changes.py <base> <head>`

Limits:
- A force push or the first push of a branch is not handled.
- An entry spread over two files is compared per file.
- XML comments are only compared for map labels.
