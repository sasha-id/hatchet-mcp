"""Cross-check the committed mcp-tools.yaml against the committed spec.

Runs against real files (no fixtures) so a fresh-fetched spec that renames
operationIds breaks CI before it breaks a user's startup.
"""
from pathlib import Path

import yaml

from hatchet_mcp.server import _validate_curation
from hatchet_mcp.spec import index_operations, load_spec


import hatchet_mcp

PKG_ROOT = Path(hatchet_mcp.__file__).resolve().parent


def test_curation_matches_committed_spec():
    spec_path = PKG_ROOT / "hatchet-openapi.yaml"
    curation_path = PKG_ROOT / "mcp-tools.yaml"

    assert spec_path.exists(), (
        f"Missing {spec_path}. Run ./scripts/fetch-spec.sh main."
    )
    assert curation_path.exists(), f"Missing {curation_path}."

    spec_dict = load_spec(str(spec_path))
    operations = index_operations(spec_dict)
    curation = yaml.safe_load(curation_path.read_text())["tools"]

    # Raises RuntimeError listing offending entries if anything drifts.
    _validate_curation(operations, curation)


def test_every_curated_op_has_json_body_or_none():
    """v1 doesn't support multipart/form-encoded bodies; assert none slipped in."""
    spec_path = PKG_ROOT / "hatchet-openapi.yaml"
    curation_path = PKG_ROOT / "mcp-tools.yaml"
    spec_dict = load_spec(str(spec_path))
    operations = index_operations(spec_dict)
    curation = yaml.safe_load(curation_path.read_text())["tools"]

    bad: list[tuple[str, list[str]]] = []
    for entry in curation:
        _, _, op = operations[entry["operationId"]]
        body = op.get("requestBody")
        if not isinstance(body, dict):
            continue
        content_types = list((body.get("content") or {}).keys())
        if content_types and "application/json" not in content_types:
            bad.append((entry["operationId"], content_types))

    assert not bad, (
        f"v1 only handles application/json bodies; offenders: {bad}. "
        "Remove these from mcp-tools.yaml until v1 grows multipart support."
    )
