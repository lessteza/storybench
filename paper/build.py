"""Build paper/storybench.pdf from storybench.typ, results.yaml and the figures.

    .venv/bin/pip install -e '.[paper]' && .venv/bin/python paper/build.py

To update the paper: change the numbers in results.yaml, the words in storybench.typ, and add a
line to the change log at the end.
"""

from pathlib import Path

import typst
import yaml

from figures import draw

HERE = Path(__file__).resolve().parent

if __name__ == "__main__":
    draw(yaml.safe_load((HERE / "results.yaml").read_text()), HERE / "figures")
    typst.compile(HERE / "storybench.typ", output=HERE / "storybench.pdf", root=HERE)
    print(f"wrote {HERE / 'storybench.pdf'}")
