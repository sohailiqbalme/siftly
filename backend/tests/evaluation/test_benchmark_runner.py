"""RM-02 regression tests for docs/benchmark/run_deterministic.py.

Isolation (dummy credentials never reach a provider), argument and
CSV validation, no-overwrite atomic writes, and version sync with the
scorer. The full 65-question run is exercised by the recorded
benchmark runs, not by this unit file.
"""

import argparse
import importlib.util
import socket
import sys
from pathlib import Path
from types import ModuleType

import pytest
from pydantic import SecretStr

REPO_ROOT = Path(__file__).resolve().parents[3]
BENCHMARK_DIR = REPO_ROOT / "docs" / "benchmark"


def _load(name: str, filename: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, BENCHMARK_DIR / filename)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


runner = _load("benchmark_run_deterministic", "run_deterministic.py")
scorer = _load("benchmark_score_answers_runner_sync", "score_answers.py")


def _parser() -> argparse.ArgumentParser:
    return argparse.ArgumentParser()


def test_runner_and_scorer_versions_in_sync() -> None:
    assert runner.SCORER_VERSION == scorer.SCORER_VERSION


def test_provider_isolation_blanks_dummy_credentials_and_restores() -> None:
    from app.core.config import settings

    original = settings.gemini_api_key
    settings.gemini_api_key = SecretStr("dummy-gemini-key")
    settings.groq_api_key = SecretStr("dummy-groq-key")
    try:
        with runner.provider_isolation():
            for field in runner._PROVIDER_SETTING_FIELDS:
                assert getattr(settings, field).get_secret_value() == ""
            assert settings.price_provider == "none"
        assert settings.gemini_api_key.get_secret_value() == "dummy-gemini-key"
    finally:
        settings.gemini_api_key = original
        settings.groq_api_key = SecretStr("")


def test_offline_network_guard_fails_clearly_and_restores() -> None:
    original_connect = socket.socket.connect
    with runner.offline_network_guard():
        with pytest.raises(RuntimeError, match="offline benchmark"):
            socket.create_connection(("example.invalid", 443))
        with pytest.raises(RuntimeError, match="offline benchmark"):
            socket.getaddrinfo("example.invalid", 443)
    assert socket.socket.connect is original_connect


def test_load_questions_validation(tmp_path: Path) -> None:
    good = tmp_path / "q.csv"
    good.write_text(
        "id,company,question,language\nA01,Apple (AAPL),What?,en\n",
        encoding="utf-8",
    )
    assert runner._load_questions(_parser(), good)[0]["id"] == "A01"

    duplicate_ids = tmp_path / "dup.csv"
    duplicate_ids.write_text(
        "id,company,question,language\nA01,Apple (AAPL),What?,en\nA01,Apple (AAPL),Again?,en\n",
        encoding="utf-8",
    )
    with pytest.raises(SystemExit):
        runner._load_questions(_parser(), duplicate_ids)

    duplicate_columns = tmp_path / "dupcol.csv"
    duplicate_columns.write_text(
        "id,id,company,question,language\nA01,A01,Apple,What?,en\n",
        encoding="utf-8",
    )
    with pytest.raises(SystemExit):
        runner._load_questions(_parser(), duplicate_columns)

    missing_column = tmp_path / "missing.csv"
    missing_column.write_text("id,question\nA01,What?\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        runner._load_questions(_parser(), missing_column)

    bad_utf8 = tmp_path / "bad.csv"
    bad_utf8.write_bytes(b"id,company,question,language\nA01,\xff,What?,en\n")
    with pytest.raises(SystemExit):
        runner._load_questions(_parser(), bad_utf8)

    with pytest.raises(SystemExit):
        runner._load_questions(_parser(), tmp_path / "nope.csv")


def test_out_path_validation_and_no_overwrite(tmp_path: Path) -> None:
    questions = tmp_path / "questions.csv"
    questions.write_text("id,company,question,language\n", encoding="utf-8")
    out = tmp_path / "run" / "answers.csv"
    metadata = runner._validate_out_path(_parser(), out, questions)
    assert metadata.name == "answers.metadata.json"
    with pytest.raises(SystemExit):
        runner._validate_out_path(_parser(), tmp_path / "answers.txt", questions)
    with pytest.raises(SystemExit):
        runner._validate_out_path(_parser(), questions, questions)

    runner._write_pair(out, b"a,b\n", b"{}\n")
    assert out.read_text(encoding="utf-8") == "a,b\n"
    assert metadata.read_bytes() == b"{}\n"
    with pytest.raises(SystemExit):
        runner._validate_out_path(_parser(), out, questions)
    with pytest.raises(FileExistsError):
        runner._write_new(out, b"overwrite attempt")
    assert out.read_text(encoding="utf-8") == "a,b\n"  # history intact


def test_write_pair_rolls_back_answers_when_metadata_exists(tmp_path: Path) -> None:
    out = tmp_path / "answers.csv"
    (tmp_path / "answers.metadata.json").write_bytes(b"old")
    with pytest.raises(FileExistsError):
        runner._write_pair(out, b"new answers", b"new metadata")
    assert not out.exists()
    assert (tmp_path / "answers.metadata.json").read_bytes() == b"old"
