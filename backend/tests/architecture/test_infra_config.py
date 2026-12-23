"""Infrastructure configuration regression tests (RM-01: AUD-001, 017, 019, 037).

Validates effective Docker Compose configuration via `docker compose config`
(using `--env-file /dev/null` and disposable test passwords so the real `.env`
is never read), Nginx reverse-proxy body/timeout rules against backend config,
and FastAPI voice/default body-limit boundaries.
"""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml
from fastapi.testclient import TestClient

from app.main import app
from app.modules.m8_assistant.schemas import MAX_AUDIO_BASE64_LENGTH

REPO_ROOT = Path(__file__).resolve().parents[3]
DEV_COMPOSE = REPO_ROOT / "docker-compose.yml"
STAGING_COMPOSE = REPO_ROOT / "docker-compose.staging.yml"
NGINX_CONF = REPO_ROOT / "infra" / "nginx-frontend.conf"
RATE_LIMITS_YAML = REPO_ROOT / "config" / "rate_limits.yaml"
PROVIDERS_YAML = REPO_ROOT / "config" / "providers.yaml"

_DEV_TEST_PW = "test-only-dev-password-not-a-secret"
_STAGING_TEST_PW = "test-only-staging-password-not-a-secret"


def _has_docker_compose() -> bool:
    if shutil.which("docker") is None:
        return False
    probe = subprocess.run(
        ["docker", "compose", "version"],
        capture_output=True,
        text=True,
        check=False,
    )
    return probe.returncode == 0


def _compose_env(**overrides: str | None) -> dict[str, str]:
    base = {"PATH": os.environ.get("PATH", ""), "HOME": os.environ.get("HOME", "")}
    for key, value in overrides.items():
        if value is not None:
            base[key] = value
    return base


def _run_compose(
    compose_file: Path,
    *args: str,
    env: dict[str, str],
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            "docker",
            "compose",
            "--env-file",
            os.devnull,
            "-f",
            str(compose_file),
            *args,
        ],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def _effective_compose(compose_file: Path, env: dict[str, str]) -> dict[str, Any]:
    proc = _run_compose(compose_file, "config", "--format", "json", env=env)
    assert proc.returncode == 0, proc.stderr
    parsed: dict[str, Any] = json.loads(proc.stdout)
    return parsed


def _parse_nginx_locations(text: str) -> dict[str, str]:
    """Extract top-level `location <expr> { ... }` bodies from nginx-frontend.conf."""
    locations: dict[str, str] = {}
    pos = 0
    pattern = re.compile(r"location\s+([^{]+?)\s*\{")
    while match := pattern.search(text, pos):
        key = " ".join(match.group(1).split())
        depth = 1
        idx = match.end()
        while idx < len(text) and depth > 0:
            if text[idx] == "{":
                depth += 1
            elif text[idx] == "}":
                depth -= 1
            idx += 1
        assert depth == 0, f"Unbalanced braces in nginx location {key!r}"
        locations[key] = text[match.end() : idx - 1]
        pos = idx
    return locations


def _parse_size_bytes(raw: str) -> int:
    match = re.fullmatch(r"(\d+)([kKmMgG]?)", raw.strip())
    assert match is not None, f"Unrecognized nginx size: {raw!r}"
    value = int(match.group(1))
    unit = match.group(2).lower()
    factor = {"": 1, "k": 1024, "m": 1024**2, "g": 1024**3}[unit]
    return value * factor


def _parse_seconds(raw: str) -> int:
    match = re.fullmatch(r"(\d+)s", raw.strip())
    assert match is not None, f"Unrecognized nginx timeout: {raw!r}"
    return int(match.group(1))


def _directive(block: str, name: str) -> str:
    match = re.search(rf"^\s*{re.escape(name)}\s+([^;]+);", block, flags=re.MULTILINE)
    assert match is not None, f"Missing nginx directive {name!r}"
    return match.group(1).strip()


# --- Docker Compose effective configuration (AUD-001, AUD-019, AUD-037) ------


@pytest.mark.skipif(not _has_docker_compose(), reason="docker compose CLI not installed")
def test_dev_compose_valid_without_staging_credentials() -> None:
    """AUD-019: dev config passes without STAGING_POSTGRES_PASSWORD."""
    without_staging = _run_compose(
        DEV_COMPOSE,
        "config",
        "--quiet",
        env=_compose_env(POSTGRES_PASSWORD=_DEV_TEST_PW),
    )
    assert without_staging.returncode == 0, without_staging.stderr

    with_staging = _run_compose(
        DEV_COMPOSE,
        "config",
        "--quiet",
        env=_compose_env(
            POSTGRES_PASSWORD=_DEV_TEST_PW,
            STAGING_POSTGRES_PASSWORD=_STAGING_TEST_PW,
        ),
    )
    assert with_staging.returncode == 0, with_staging.stderr


@pytest.mark.skipif(not _has_docker_compose(), reason="docker compose CLI not installed")
@pytest.mark.parametrize("staging_pw", [None, ""])
def test_staging_compose_rejects_missing_or_empty_password(staging_pw: str | None) -> None:
    """AUD-019: staging fails safely when STAGING_POSTGRES_PASSWORD is unset or empty."""
    proc = _run_compose(
        STAGING_COMPOSE,
        "config",
        "--quiet",
        env=_compose_env(STAGING_POSTGRES_PASSWORD=staging_pw),
    )
    assert proc.returncode != 0
    assert "STAGING_POSTGRES_PASSWORD" in proc.stderr


@pytest.mark.skipif(not _has_docker_compose(), reason="docker compose CLI not installed")
def test_dev_compose_rejects_missing_postgres_password() -> None:
    """Dev config must still require POSTGRES_PASSWORD with no default."""
    proc = _run_compose(DEV_COMPOSE, "config", "--quiet", env=_compose_env())
    assert proc.returncode != 0
    assert "POSTGRES_PASSWORD" in proc.stderr


@pytest.mark.skipif(not _has_docker_compose(), reason="docker compose CLI not installed")
def test_postgres_18_mounts_and_environment_isolation() -> None:
    """AUD-001 & AUD-019: Postgres 18 uses /var/lib/postgresql; dev & staging isolated."""
    dev = _effective_compose(DEV_COMPOSE, _compose_env(POSTGRES_PASSWORD=_DEV_TEST_PW))
    staging = _effective_compose(
        STAGING_COMPOSE, _compose_env(STAGING_POSTGRES_PASSWORD=_STAGING_TEST_PW)
    )

    assert dev["name"] != staging["name"]
    assert "staging-db" not in dev["services"]
    assert "staging-backend" not in dev["services"]
    assert "staging-frontend" not in dev["services"]

    dev_db = dev["services"]["db"]
    stg_db = staging["services"]["staging-db"]
    assert dev_db["image"] == "postgres:18"
    assert stg_db["image"] == "postgres:18"

    dev_mounts = {v["target"]: v["source"] for v in dev_db["volumes"]}
    stg_mounts = {v["target"]: v["source"] for v in stg_db["volumes"]}
    assert "/var/lib/postgresql" in dev_mounts
    assert "/var/lib/postgresql/data" not in dev_mounts
    assert "/var/lib/postgresql" in stg_mounts
    assert "/var/lib/postgresql/data" not in stg_mounts
    assert dev_mounts["/var/lib/postgresql"] != stg_mounts["/var/lib/postgresql"]

    stg_backend = staging["services"]["staging-backend"]
    assert "env_file" not in stg_backend or not stg_backend["env_file"]
    assert stg_db["environment"]["POSTGRES_PASSWORD"] == _STAGING_TEST_PW
    assert f":{_STAGING_TEST_PW}@staging-db:5432/" in stg_backend["environment"]["DATABASE_URL"]
    assert _DEV_TEST_PW not in stg_backend["environment"]["DATABASE_URL"]
    assert "backend" in stg_backend["networks"]["default"]["aliases"]


@pytest.mark.skipif(not _has_docker_compose(), reason="docker compose CLI not installed")
def test_all_published_ports_bind_to_loopback() -> None:
    """AUD-037: every dev and staging published host port binds 127.0.0.1."""
    dev = _effective_compose(DEV_COMPOSE, _compose_env(POSTGRES_PASSWORD=_DEV_TEST_PW))
    staging = _effective_compose(
        STAGING_COMPOSE, _compose_env(STAGING_POSTGRES_PASSWORD=_STAGING_TEST_PW)
    )
    for stack_name, cfg in (("dev", dev), ("staging", staging)):
        for svc_name, svc in cfg["services"].items():
            for port in svc.get("ports", []):
                assert port.get("host_ip") == "127.0.0.1", (
                    f"{stack_name}:{svc_name} port {port} is not loopback-bound"
                )


# --- Nginx config and voice upload boundaries (AUD-017) ----------------------


def test_nginx_voice_and_api_limits_match_backend_config() -> None:
    """AUD-017: route-scoped 8m voice cap, 1m default API cap, grounded timeouts."""
    rate_limits = yaml.safe_load(RATE_LIMITS_YAML.read_text(encoding="utf-8"))
    providers = yaml.safe_load(PROVIDERS_YAML.read_text(encoding="utf-8"))
    global_max = int(rate_limits["request_body"]["max_bytes"])
    voice_max = int(rate_limits["request_body"]["voice_max_bytes"])
    stt_timeout = int(providers["voice"]["groq"]["timeout_seconds"])
    stt_attempts = int(providers["voice"]["groq"]["max_retries"]) + 1
    llm_budget = int(providers["llm"]["total_budget_seconds"])

    text = NGINX_CONF.read_text(encoding="utf-8")
    assert text.count("{") == text.count("}")
    assert "server_tokens off;" in text
    assert "listen 8080;" in text

    locations = _parse_nginx_locations(text)
    transcribe_loc = "= /api/v1/assistant/transcribe"
    voice_loc = "~ ^/api/v1/assistant/companies/[^/]+/voice$"
    default_api_loc = "/api/"

    assert transcribe_loc in locations
    assert voice_loc in locations
    assert default_api_loc in locations

    # Regex matches company voice endpoint and does not widen /ask.
    voice_regex = re.compile(voice_loc.removeprefix("~ ").strip())
    assert voice_regex.match("/api/v1/assistant/companies/sec:0000320193/voice")
    assert not voice_regex.match("/api/v1/assistant/companies/sec:0000320193/ask")

    # Size limits match backend config and cover max base64 JSON payload.
    assert _parse_size_bytes(_directive(locations[default_api_loc], "client_max_body_size")) == (
        global_max
    )
    for key, min_read in (
        (transcribe_loc, stt_timeout * stt_attempts),
        (voice_loc, stt_timeout * stt_attempts + llm_budget),
    ):
        block = locations[key]
        limit_bytes = _parse_size_bytes(_directive(block, "client_max_body_size"))
        assert limit_bytes >= voice_max
        assert limit_bytes > MAX_AUDIO_BASE64_LENGTH + 8192
        assert _parse_seconds(_directive(block, "proxy_connect_timeout")) >= 5
        assert _parse_seconds(_directive(block, "proxy_send_timeout")) >= 30
        assert _parse_seconds(_directive(block, "proxy_read_timeout")) >= min_read

    # All API proxy locations preserve forwarding headers and inherit CSP.
    for key in (transcribe_loc, voice_loc, default_api_loc):
        block = locations[key]
        assert "add_header" not in block
        assert "proxy_pass http://backend:8000;" in block
        assert "proxy_http_version 1.1;" in block
        for header in ("Host", "X-Real-IP", "X-Forwarded-For", "X-Forwarded-Proto"):
            assert f"proxy_set_header {header} " in block


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/assistant/transcribe",
        "/api/v1/assistant/companies/sec:0000320193/voice",
    ],
)
def test_backend_voice_endpoints_accept_valid_size_and_reject_oversized(path: str) -> None:
    """Both voice routes pass max-valid JSON envelope (401, not 413) and reject >8 MiB."""
    client = TestClient(app)
    valid_envelope = b'{"audio_base64":"' + (b"A" * MAX_AUDIO_BASE64_LENGTH) + b'"}'
    assert len(valid_envelope) < 8 * 1024 * 1024
    ok_res = client.post(path, content=valid_envelope, headers={"Content-Type": "application/json"})
    assert ok_res.status_code == 401

    oversized = b"x" * (8 * 1024 * 1024 + 1)
    big_res = client.post(path, content=oversized, headers={"Content-Type": "application/json"})
    assert big_res.status_code == 413
    assert big_res.json()["error"] == "payload_too_large"
