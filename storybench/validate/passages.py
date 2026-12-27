"""Local sentence vectors shared by E42 and E43. Only the optional 'passages' extra runs the encoder."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import closing
from itertools import batched
from pathlib import Path

import numpy as np

from storybench.config import DATA

FILES = {
    "model.onnx": "6fd5d72fe4589f189f8ebc006442dbb529bb7ce38f8082112682524616046452",
    "tokenizer.json": "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
}
FOLDER = DATA / "external" / "minilm"
CACHE = DATA / "validation" / "passages.sqlite"
WIDTH, LIMIT = 384, 256


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"""(?<=[.!?])\s+|(?<=[.!?]["”’'])\s+|\n+""", text) if s.strip()]


def unit(x: np.ndarray) -> np.ndarray:
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-12)


class Encoder:
    def __init__(self, folder: Path = FOLDER) -> None:
        import onnxruntime as ort
        from tokenizers import Tokenizer, Truncation

        for filename, expected in FILES.items():
            path = folder / filename
            if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                raise ValueError(f"Missing or unexpected {filename}. See scripts/fetch_data.sh passages.")
        tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        tokenizer.padding = None
        tokenizer.truncation = Truncation(max_length=LIMIT)
        self.tokenizer = tokenizer.compile()
        ort.disable_telemetry_events()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 4
        self.model = ort.InferenceSession(str(folder / "model.onnx"), options, providers=["CPUExecutionProvider"])

    def __call__(self, lines: list[str]) -> np.ndarray:
        tokens = [e.ids for e in self.tokenizer.encode_batch(lines)]
        out = np.empty((len(lines), WIDTH), dtype=np.float32)
        # Group similar lengths so long sentences don't slow down the rest.
        for batch in batched(sorted(range(len(lines)), key=lambda i: len(tokens[i])), 64):
            ids = np.zeros((len(batch), len(tokens[batch[-1]])), dtype=np.int64)
            mask = np.zeros_like(ids)
            for i, j in enumerate(batch):
                ids[i, :len(tokens[j])] = tokens[j]
                mask[i, :len(tokens[j])] = 1
            hidden, = self.model.run(None, {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)})
            hidden *= mask[:, :, None]
            out[list(batch)] = unit(hidden.sum(axis=1) / mask.sum(axis=1, keepdims=True))
        return out


def vectors(texts: Iterable[str], cache: Path = CACHE, *, encoder_factory=Encoder) -> Iterator[tuple[str, np.ndarray]]:
    """Stream one matrix per distinct text in input order, even after a partial cache replay."""
    cache.parent.mkdir(parents=True, exist_ok=True)
    encode = None
    with closing(sqlite3.connect(cache)) as db:
        db.execute("CREATE TABLE IF NOT EXISTS embeddings (id TEXT PRIMARY KEY, data BLOB NOT NULL)")
        for batch in batched(dict.fromkeys(texts), 64):
            todo, lines, ready = [], [], {}
            for text in batch:
                parts = sentences(text)
                if not parts:
                    raise ValueError("Cannot embed an empty story")
                key = hashlib.sha256(json.dumps([FILES, LIMIT, "mean-v1", parts]).encode()).hexdigest()
                row = db.execute("SELECT data FROM embeddings WHERE id=?", (key,)).fetchone()
                if row:
                    ready[text] = np.frombuffer(row[0], dtype="<f4").reshape(len(parts), WIDTH)
                else:
                    todo.append((text, key, len(lines), len(lines) + len(parts)))
                    lines.extend(parts)
            if todo:
                if encode is None:
                    encode = encoder_factory()
                matrix = encode(lines).astype("<f4", copy=False)
                with db:
                    db.executemany("INSERT OR IGNORE INTO embeddings VALUES (?, ?)",
                                   [(key, matrix[i:j].tobytes()) for _, key, i, j in todo])
                for text, _, i, j in todo:
                    ready[text] = matrix[i:j]
            for text in batch:
                yield text, ready[text]
