"""Every stage script writes its paradata to PARADATA_DIR, where run_pipeline.py collects them.

Stages 1 and 2 wrote to "$OUTPUT_DIR/paradata" while stages 3 and 4 wrote to PARADATA_DIR. With the shipped
config the two are the same folder; with any other PARADATA_DIR the merged run summary named stages 3 and 4
only, and said nothing about the two it had lost.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = sorted(REPO.glob("api_*.sh"))
PARADATA_DIR_ARG = re.compile(r'--paradata-dir\s+"([^"]+)"')


def test_the_stage_scripts_are_found():
    assert {p.name for p in SCRIPTS} >= {
        "api_1_manifest.sh",
        "api_2_udp.sh",
        "api_3_nt.sh",
        "api_4_stats.sh",
    }


@pytest.mark.parametrize("script", SCRIPTS, ids=lambda p: p.name)
def test_the_stage_writes_its_paradata_to_paradata_dir(script):
    args = PARADATA_DIR_ARG.findall(script.read_text(encoding="utf-8"))
    assert args, f"{script.name} passes no --paradata-dir"
    assert all(a.startswith("${PARADATA_DIR") for a in args), f"{script.name}: {args}"
