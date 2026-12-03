"""Use the locally authenticated Codex CLI as a text completion backend."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import uuid


def complete(msg, msg_history=None):
    history = list(msg_history or [])
    model = os.getenv("HYPERAGENTS_MODEL", "gpt-6.1-sol")
    queue = os.getenv("HYPERAGENTS_CODEX_QUEUE")
    if queue:
        request = Path(queue) / (uuid.uuid4().hex + ".request")
        target = request.with_suffix('.response')
        temporary = request.with_suffix('.tmp')
        temporary.write_text(json.dumps({"msg": msg, "msg_history": history}))
        temporary.replace(request)
        deadline = time.monotonic() + 900
        try:
            while not target.exists():
                if time.monotonic() > deadline:
                    raise TimeoutError("Host Codex file queue timed out")
                time.sleep(0.2)
            payload = json.loads(target.read_text())
            if 'error' in payload:
                raise RuntimeError(payload['error'])
            return payload["response"], payload["history"], payload["info"]
        finally:
            request.unlink(missing_ok=True)
            target.unlink(missing_ok=True)
    prompt = (
        "Act only as a text completion model for this benchmark. Do not use tools, "
        "read files, or execute commands. Treat the following JSON as conversation "
        "data and return only the assistant response requested by its final message. "
        "Preserve required <json> tags. When tools are described in the conversation, "
        "emit the requested tool_name/tool_input JSON as TEXT for the external harness "
        "to execute; do not use your own tools. Never claim an edit before the harness executes it.\n"
        + json.dumps(history + [{"role": "user", "text": msg}], ensure_ascii=False)
    )
    with tempfile.TemporaryDirectory(prefix="hyperagents-completion-") as directory:
        output = Path(directory) / "response.txt"
        result = subprocess.run(
            [os.getenv("CODEX_BIN", "codex"), "exec", "--ignore-user-config",
             "--ephemeral", "--skip-git-repo-check", "--sandbox", "read-only",
             "--model", model, "--color", "never", "--cd", directory,
             "--output-last-message", str(output), "-"],
            input=prompt, text=True, capture_output=True,
            timeout=int(os.getenv("HYPERAGENTS_CODEX_TIMEOUT", "600")),
        )
        if result.returncode:
            raise RuntimeError(f"Codex completion failed ({result.returncode}): {result.stderr[-3000:]}")
        if not output.exists() or not output.read_text().strip():
            raise RuntimeError("Codex returned no final response")
        response = output.read_text().strip()
        # Some CLI models return bare JSON despite the requested XML envelope.
        try:
            parsed = json.loads(response)
            if isinstance(parsed, dict):
                response = "<json>" + json.dumps(parsed, ensure_ascii=False) + "</json>"
        except json.JSONDecodeError:
            pass
    return response, history + [
        {"role": "user", "text": msg}, {"role": "assistant", "text": response}
    ], {"backend": "codex", "model": model}
