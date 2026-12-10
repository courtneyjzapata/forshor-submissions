"""Build or check the recorded catalyst-preparation words (`evaluation/export_v2/data/b2_preparation/words-v1.json`).

    PYTHONPATH=<synthback>/src python scripts/b2_preparation_words.py build OUT.json [--workers N]
    PYTHONPATH=<synthback>/src python scripts/b2_preparation_words.py check [--workers N]

Run it with the interpreter and checkout of the certified synthesiser (Ross-Selinger through pygridsynth 2.0.0). It calls
`words_for` of the frozen `b2_prep_driver.py` for every (delta, b) the standalone board's `uniform_b` can return
(b = 4..64 at each of the four deltas, preparation budget = delta / 4), so every word is verified from the exact ring in
projective operator norm before it is recorded. `check` rebuilds the table and compares it with the committed file byte
for byte; `build` writes the file and prints its sha256, which `pin.json` and `b2_preparation.TABLE_SHA256` name.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPORT = ROOT / "evaluation" / "export_v2"
DRIVER = EXPORT / "b2_prep_driver.py"
TABLE = EXPORT / "data" / "b2_preparation" / "words-v1.json"
SCHEMA = "forshor.b2-preparation-words/v1"
#: the standalone board's preparation budget at each delta: delta x ROTATION_FRACTION (1/2) / 2 = delta / 4
BUDGETS = {"1e-2": Fraction(1, 400), "3e-4": Fraction(3, 40000), "1e-4": Fraction(1, 40000), "1e-6": Fraction(1, 4000000)}
B_MIN, B_MAX = 4, 64


def one(job):
    delta, b = job
    spec = importlib.util.spec_from_file_location("b2_prep_driver", DRIVER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    made = module.words_for(b, BUDGETS[delta])
    words = made["words"]
    return delta, b, [words[str(Fraction((1 << k) - 1, 1 << k))] for k in range(4, b + 1)]


def build(workers: int) -> bytes:
    jobs = [(delta, b) for delta in BUDGETS for b in range(B_MIN, B_MAX + 1)]
    words: dict = {delta: {} for delta in BUDGETS}
    with ProcessPoolExecutor(workers) as pool:
        for delta, b, row in pool.map(one, jobs):
            words[delta][str(b)] = row
    doc = {"schema": SCHEMA, "metric": "op_projective", "budgets": {d: str(v) for d, v in BUDGETS.items()}, "words": words}
    return (json.dumps(doc, sort_keys=True, separators=(",", ":")) + "\n").encode()


def main(argv) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("mode", choices=("build", "check"))
    parser.add_argument("out", nargs="?")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args(argv)
    data = build(args.workers)
    digest = hashlib.sha256(data).hexdigest()
    if args.mode == "build":
        if not args.out:
            parser.error("build needs OUT.json")
        Path(args.out).write_bytes(data)
        print(f"wrote {args.out}: {len(data)} bytes, sha256 {digest}")
        return 0
    same = TABLE.read_bytes() == data
    print(f"rebuilt table sha256 {digest}: {'identical to' if same else 'DIFFERS from'} the committed file")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
