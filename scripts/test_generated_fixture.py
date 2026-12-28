"""Validate generated output in an isolated temporary directory without live data."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

from yy_engine.pipeline import run
from yy_engine.util import iso_z, utcnow

ROOT = Path(__file__).resolve().parents[1]


def main():
    now = utcnow()
    examples = [
        {"title": "Official agency publishes economic sanctions review for Europe",
         "summary": "Public regulatory analysis and economic policy update.",
         "url": "https://example.invalid/one", "source_id": "fixture-a", "source_class": "primary_official",
         "source_reliability": .98, "evidence_type": "official_data", "published": iso_z(now),
         "default_domain": "ECONOMIC"},
        {"title": "Department publishes international labor protection report",
         "summary": "Human trafficking and forced labor protections.",
         "url": "https://example.invalid/two", "source_id": "fixture-b", "source_class": "primary_official",
         "source_reliability": .97, "evidence_type": "official_statement", "published": iso_z(now),
         "default_domain": "ECONOMIC"},
    ]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        shutil.copytree(ROOT/"config",root/"config")
        shutil.copytree(ROOT/"scripts",root/"scripts")
        with patch("yy_engine.pipeline.collect_sources", return_value=(examples, [])):
            run(root,now=now)
        subprocess.run([sys.executable,str(root/"scripts/validate_generated.py")],check=True)


if __name__ == "__main__":
    main()
