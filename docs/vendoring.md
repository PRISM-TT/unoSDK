# Protocol provenance

The authoritative UNO engine/contract lives in `UNO/src/triad_uno`. SDK and
benchmark images carry independent copies of protocol.py and JSON schemas;
participants never need the trusted engine installed. `VENDOR.json` records
normalized UTF-8 SHA-256 per source file for event-runtime-v2. Hashes identify
reviewable working-tree changes without inventing a Git commit SHA.

From the outer workspace run `python UNO/tools/sync_sdk.py`, then
`python UNO/tools/sync_sdk.py --check` and the SDK compatibility tests. The check
compares the actual authoritative files, copies and recorded hashes. A historical
Git-based vendor manifest is still understood by the compatibility test.
No `local_evaluator/VENDOR.json` or vendor_local_evaluator script existed in this
checkout; the issue register's two-SHA observation does not apply to these files.
Record released organizer and SDK Git commits alongside image digests.
