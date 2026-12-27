# E74 · Before opening the answer columns

Protocol `264a341`. Frozen the signed A-minus-B predictions of all five
methods and the order control on 800 triples. No use of annotation fields.
The two labeled JSONL files are public, with hashes fixed in the code.

- Predictions `9cbdec3c49b7b18d443a29261a427f2f9a2308761353f2bc20f982e772bab0e8`
- 233 triples with no repeated story, indices `110ba2f0e71a766dff0b3b13b97a255e17e6e983a2cf7db9653f99535e495b91`

Run `.venv/bin/python -m storybench.validate.narrative predict` with the
pinned MiniLM files before `report`. The digest includes full floating-point
scores and can vary between numerical runtimes. Keep the source snapshot
and the existing cache for exact private replays.
