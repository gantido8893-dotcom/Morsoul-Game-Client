"""Tests for checkpoint_bridge profileId assignment and re-sealing."""

from __future__ import annotations

import hashlib
import hmac
import json
import uuid

from morsoul_launcher.checkpoint_bridge import (
    _SEAL_KEY,
    _canonicalize,
    _to_canonical,
    ensure_checkpoint_profile_id,
    repair_checkpoint_scene,
)


def _make_checkpoint(profile_id: str, scene: str = "Hub_LowerMarket") -> str:
    pl = {
        "saveVersion": 4,
        "profileId": profile_id,
        "playerName": "Detective",
        "currentCase": 1,
        "checkpointSceneName": scene,
        "currentSceneId": scene,
    }
    return json.dumps({"payload": json.dumps(pl), "stateHash": "", "seal": ""})


def _verify_seal(content: str) -> tuple[dict, str, str]:
    outer = json.loads(content)
    pl = json.loads(outer["payload"])
    expected_hash = hashlib.sha256(_canonicalize(_to_canonical(pl)).encode("utf-8")).hexdigest()
    seal_msg = f"{pl.get('profileId') or 'local'}:{int(pl.get('saveVersion', 4))}:{expected_hash}".encode("utf-8")
    expected_seal = hmac.new(_SEAL_KEY, seal_msg, hashlib.sha256).hexdigest()
    assert outer["stateHash"] == expected_hash
    assert outer["seal"] == expected_seal
    return pl, expected_hash, expected_seal


def test_assigns_uuid_for_local_and_empty_profile_id() -> None:
    for initial_id in ("local", "LOCAL", "", "   "):
        updated, changed = ensure_checkpoint_profile_id(_make_checkpoint(initial_id))
        assert changed is True
        pl, _, _ = _verify_seal(updated)
        parsed = uuid.UUID(pl["profileId"])
        assert str(parsed) == pl["profileId"]


def test_preserves_existing_unique_profile_id() -> None:
    existing = str(uuid.uuid4())
    raw = _make_checkpoint(existing)
    updated, changed = ensure_checkpoint_profile_id(raw)
    assert changed is False
    assert updated == raw


def test_repair_checkpoint_scene_and_assign_id_together() -> None:
    raw = _make_checkpoint("local", scene="Title")
    repaired, scene_changed = repair_checkpoint_scene(raw)
    assert scene_changed is True
    final, id_changed = ensure_checkpoint_profile_id(repaired)
    assert id_changed is True
    pl, _, _ = _verify_seal(final)
    assert pl["checkpointSceneName"] == "Hub_LowerMarket"
    assert pl["profileId"] != "local"
