#!/usr/bin/env python3
"""Entrypoint for make.fun competition news-image-20261128.

Copies the pre-rendered entry.png (built by render.py in this repository)
to the output directory. Standard library only, no network, deterministic:
a byte-identical copy, so both grader runs write the same bytes.
"""
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "entry.png")


def main():
    if not os.path.exists(SRC):
        raise SystemExit("entry.png missing next to main.py")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    shutil.copyfile(SRC, os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
