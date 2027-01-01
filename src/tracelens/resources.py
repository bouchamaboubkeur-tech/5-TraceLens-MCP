"""Bundled examples in an installed wheel or a source checkout."""
from pathlib import Path

DATA = Path(__file__).resolve().parent / "samples"
if not DATA.is_dir():
    DATA = Path(__file__).resolve().parents[2] / "examples"
