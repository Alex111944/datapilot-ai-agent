"""Run one ephemeral Codex turn in an empty working directory."""
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


def call(prompt, schema=None):
    cli = shutil.which("codex")
    if not cli:
        raise RuntimeError("未找到 Codex CLI，请检查 PATH。")
    with tempfile.TemporaryDirectory(prefix="datapilot-") as folder:
        root = Path(folder)
        reply = root/"reply.txt"
        env = os.environ.copy()
        env["CODEX_SQLITE_HOME"] = str(root/"state")
        (root/"state").mkdir()
        args = [cli, "exec", "--ephemeral", "--skip-git-repo-check", "--ignore-user-config",
                "--sandbox", "read-only", "-c", "features.shell_tool=false",
                "-c", "features.plugins=false", "-o", str(reply)]
        if schema:
            spec = root/"schema.json"
            spec.write_text(json.dumps(schema), encoding="utf8")
            args.extend(["--output-schema", str(spec)])
        try:
            p = subprocess.run(args+["-"], input=prompt.encode(), cwd=folder, env=env,
                               capture_output=True, timeout=90, creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        except subprocess.TimeoutExpired:
            raise RuntimeError("Codex 超过 90 秒未返回，请检查网络。") from None
        if p.returncode or not reply.exists():
            msg = p.stderr.decode("utf8","replace").lower()
            if "os error 5" in msg:
                raise RuntimeError("Codex 初始化权限不足，请检查用户 .codex 下 installation_id、tmp 和 .tmp 的写权限。")
            if "not logged in" in msg or "401" in msg:
                raise RuntimeError("请先在终端运行 codex login。")
            if "usage limit" in msg or "quota" in msg:
                raise RuntimeError("Codex 额度不足，请稍后重试。")
            raise RuntimeError(f"Codex 调用失败（退出码 {p.returncode}），请检查登录状态、版本和网络。")
        content = reply.read_text(encoding="utf8").strip()
        return json.loads(content) if schema else content
