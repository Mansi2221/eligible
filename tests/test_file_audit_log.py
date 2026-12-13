"""Tests for FileAuditLog: persistence, reload integrity, and corrupt-file handling."""

import json

import pytest

from eligible.audit.store import FileAuditLog


def test_persists_entries_to_disk(tmp_path):
    path = str(tmp_path / "audit.jsonl")
    log = FileAuditLog(path)
    log.append("match_decision", {"patient": "P1", "verdict": "eligible"})
    log.append("human_review", {"reviewer": "R1", "approved": True})

    # Re-read from scratch and verify the chain is intact.
    log2 = FileAuditLog(path)
    assert len(log2) == 2
    assert log2.verify() is None
    entries = log2.entries()
    assert entries[0]["event_type"] == "match_decision"
    assert entries[1]["event_type"] == "human_review"


def test_reload_preserves_hash_chain(tmp_path):
    path = str(tmp_path / "audit.jsonl")
    log = FileAuditLog(path)
    first = log.append("event", {"n": 1})
    second = log.append("event", {"n": 2})

    log2 = FileAuditLog(path)
    # Appending to the reloaded log should link to the same head hash.
    third = log2.chain.append("event", {"n": 3})
    assert third.prev_hash == second.entry_hash
    assert log2.verify() is None


def test_append_after_reload_continues_chain(tmp_path):
    path = str(tmp_path / "audit.jsonl")
    log = FileAuditLog(path)
    log.append("event", {"n": 1})

    # Reload and append a new entry.
    log2 = FileAuditLog(path)
    log2.append("event", {"n": 2})
    assert len(log2) == 2
    assert log2.verify() is None

    # Third load should see both entries.
    log3 = FileAuditLog(path)
    assert len(log3) == 2
    assert log3.verify() is None


def test_corrupt_line_raises(tmp_path):
    path = tmp_path / "audit.jsonl"
    path.write_text("not valid json\n")
    with pytest.raises(ValueError, match="Corrupt audit log at line 1"):
        FileAuditLog(str(path))


def test_missing_file_starts_empty(tmp_path):
    path = str(tmp_path / "nonexistent" / "audit.jsonl")
    log = FileAuditLog(path)
    assert len(log) == 0
    assert log.verify() is None


def test_empty_file_starts_empty(tmp_path):
    path = tmp_path / "audit.jsonl"
    path.write_text("")
    log = FileAuditLog(str(path))
    assert len(log) == 0


def test_entries_returns_all_data(tmp_path):
    path = str(tmp_path / "audit.jsonl")
    log = FileAuditLog(path)
    log.append("alpha", {"key": "value1"})
    log.append("beta", {"key": "value2"})
    entries = log.entries()
    assert len(entries) == 2
    assert entries[0]["payload"]["key"] == "value1"
    assert entries[1]["payload"]["key"] == "value2"
    # Every entry should have the standard fields.
    for e in entries:
        assert set(e.keys()) >= {"index", "event_type", "payload", "prev_hash", "entry_hash"}
