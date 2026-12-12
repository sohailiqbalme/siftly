"""Run one question against the configured local LLM and record the result.

Used by scripts/run_local_model_check.sh. The question is sent with NO
company evidence, so a correct local model answers with plain
not-available wording and any invented number must be blocked by the
same claim verifier that guards Gemini/Groq drafts. This proves the
server, model name, JSON shape, and verifier path work end to end; it
does not prove number handling with real evidence (the fake-server
unit tests cover that). Results are saved under docs/05-quality/ with
the git HEAD hash. The question text is included in the result file —
review it before committing if the question is private. The optional
LOCAL_SERVER_API_KEY is never printed, only whether one is set.

Exit codes: 0 = result recorded (answered and verified, or honestly
not run); 1 = usage error; 2 = ran but failed (provider error,
timeout, or verifier blocked the draft).
"""

import hashlib
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.core.config import settings  # noqa: E402
from app.modules.m7_explain_verify.adapters.llm_adapter import (  # noqa: E402
    LlmPrompt,
    LlmProviderError,
)
from app.modules.m7_explain_verify.adapters.local_llm_adapter import (  # noqa: E402
    LocalLlmAdapter,
)
from app.modules.m7_explain_verify.adapters.local_llm_config import (  # noqa: E402
    load_local_llm_settings,
)
from app.modules.m7_explain_verify.adapters.provider_config import (  # noqa: E402
    load_llm_settings,
)
from app.modules.m7_explain_verify.domain.verifier import verify_statements  # noqa: E402


def _git(*args: str) -> str:
    try:
        done = subprocess.run(
            ["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, timeout=10
        )
        return done.stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def _save(lines: list[str]) -> Path:
    stamp = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
    out_dir = REPO_ROOT / "docs" / "05-quality"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"local-model-check-{stamp}.txt"
    counter = 1
    while path.exists():
        counter += 1
        path = out_dir / f"local-model-check-{stamp}-{counter}.txt"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: local_model_check.py <question-file>", file=sys.stderr)
        return 1
    question_path = Path(argv[1])
    if not question_path.is_file():
        print(f"question file not found: {question_path}", file=sys.stderr)
        return 1
    question = question_path.read_text(encoding="utf-8").strip()
    if not question:
        print("question file is empty", file=sys.stderr)
        return 1

    lines = [
        "Local model check (scripts/run_local_model_check.sh)",
        f"Date: {datetime.now().astimezone().isoformat(timespec='seconds')}",
        f"HEAD: {_git('rev-parse', '--short', 'HEAD')} "
        f"(branch {_git('branch', '--show-current')})",
        f"Question file: {question_path}",
        f"Question sha256: {hashlib.sha256(question.encode('utf-8')).hexdigest()}",
        f"Question: {question}",
        "Evidence supplied: none (a correct answer invents no number)",
    ]
    binaries = [name for name in ("ollama", "llama-server", "lms") if shutil.which(name)]
    lines.append(f"Local server binaries on PATH: {', '.join(binaries) or 'none found'}")

    try:
        local = load_local_llm_settings()
    except ValueError as exc:
        lines.append(f"Result: not run: local config error: {exc}")
        print(_save(lines))
        return 2
    if local is None or not local.enabled or not local.model:
        reason = (
            "no local section in config/llm.yaml"
            if local is None
            else "local.enabled is false in config/llm.yaml"
            if not local.enabled
            else "local.model is empty in config/llm.yaml"
        )
        lines.append(f"Result: not run: {reason}")
        if not binaries:
            lines.append("not run: no local model installed (no server binary found)")
        print(_save(lines))
        return 0

    lines += [
        f"Config: base_url={local.base_url} model={local.model} "
        f"allow_non_local={local.allow_non_local} "
        f"timeout_seconds={local.timeout_seconds} "
        f"total_budget_seconds={local.total_budget_seconds} "
        f"max_output_tokens={local.max_output_tokens} "
        f"request_json_object={local.request_json_object}",
        f"LOCAL_SERVER_API_KEY set: {bool(settings.local_server_api_key.get_secret_value().strip())}",
    ]
    try:
        adapter = LocalLlmAdapter(
            load_llm_settings(),
            settings.local_server_api_key.get_secret_value(),
            local_settings=local,
        )
    except ValueError as exc:
        lines.append(f"Result: not run: config error: {exc}")
        print(_save(lines))
        return 2

    prompt = LlmPrompt(
        subject="local model check (no company evidence supplied)",
        question=question,
        evidence=[],
        findings=[],
    )
    try:
        draft = adapter.explain(prompt, deadline_seconds=local.total_budget_seconds)
    except LlmProviderError as exc:
        if exc.reason == "network_error":
            lines.append(
                f"Result: not run: local server did not answer at {local.base_url} "
                "(network_error) — is the server running and the model loaded?"
            )
            print(_save(lines))
            return 0
        lines.append(f"Result: provider error: {exc.provider}: {exc.reason}")
        print(_save(lines))
        return 2
    finally:
        adapter.close()

    checks = verify_statements(draft.statements, [], [])
    detail = draft.details[-1] if draft.details else None
    if detail is not None:
        lines.append(
            f"Attempt: provider={detail.provider} model={detail.model_version} "
            f"input_tokens={detail.input_tokens} output_tokens={detail.output_tokens} "
            f"latency_ms={detail.latency_ms:.1f} shadow_cost_usd={detail.shadow_cost_usd}"
        )
    for statement, check in zip(draft.statements, checks, strict=True):
        lines.append(
            f"Statement [{statement.kind}] supported={check.supported}: {statement.text}"
        )
        if not check.supported:
            lines.append(f"  Blocked reason: {check.reason}")
    if all(check.supported for check in checks):
        lines.append("Result: answered; every statement passed the verifier")
        print(_save(lines))
        return 0
    lines.append(
        "Result: draft BLOCKED by the verifier (the deterministic fallback "
        "would answer instead) — the model invented or misstated something"
    )
    print(_save(lines))
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
