"""Run a local, in-memory MCP round trip using disposable state. No browser, tunnel or listening port."""
import asyncio
import json
import logging
import os
import secrets
import tempfile
import time
from itertools import count
from pathlib import Path
from unittest.mock import patch

import httpx


async def check(root):
    state, project = root / "state", root / "demo"
    state.mkdir()
    project.mkdir()
    os.environ["GEMINI_BRIDGE_STATE_DIR"] = str(state)
    from gemini_bridge.native_host import dispatch
    from gemini_bridge.owner_auth import secret_connection_id
    from gemini_bridge.service import build_app

    (state / "projects.json").write_text(json.dumps({"default": "demo", "projects": {
        "demo": {"root": str(project), "tasks": {}, "instructions": []},
    }}), encoding="utf-8")
    print("[1/4] 生成临时测试日志（64 MiB），不读取个人项目。", flush=True)
    # The checkout ignores *.log. Exercise normal search without overriding ignore rules.
    test = project / "sample.txt"
    with test.open("wb") as f:
        for _ in range(64):
            f.write(b"abc\n" * 262144)
        f.write("中文 NeedLe".encode())
    origin, secret = "https://check.invalid", secrets.token_urlsafe(32)
    cid = secret_connection_id(secret)
    app = build_app(state, 47645, origin, nonce=secrets.token_urlsafe(16), plugins=[],
                    auth_mode="secret-url", secret_token=secret, approval_wait=0)
    def native(op, **fields):
        with patch("gemini_bridge.native_host.health", return_value=(origin, {})):
            reply = dispatch({"v": 1, "op": op, **fields}, state)
        if not reply["ok"]:
            raise RuntimeError("临时状态控制接口失败：" + op)
        return reply["data"]
    async with app.router.lifespan_context(app), httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url=origin,
        headers={"Accept": "application/json, text/event-stream"}, trust_env=False,
    ) as client:
        native("policy.save", projectId="demo", revision=0, policy=dict(
            connectionId=cid, read="allow", write="ask", delete="deny", command="deny",
            push="deny", power="deny", tasks={}, plugins={}))
        ticket = native("session.ticket", cid=cid, path="/app/offline-check")["sessionToken"]
        ids = count(1)

        async def tool(name, **args):
            start = time.perf_counter()
            result = await client.post("/mcp/" + secret, json={
                "jsonrpc": "2.0", "id": next(ids), "method": "tools/call",
                "params": {"name": name, "arguments": dict(args, session_id=ticket)}})
            response = result.json()["result"]
            if response.get("isError"):
                raise RuntimeError(name + " 未通过，检查副本环境和所在目录权限。")
            data = response.get("structuredContent") or json.loads(response["content"][0]["text"])
            return data, (time.perf_counter() - start) * 1000

        first, ms = await tool("read_lines", path=test.name, max_lines=100)
        if first["text"] != "abc\n" * 100 or first["next_offset"] != 400 or first["sha256"] is not None:
            raise RuntimeError("大文件预览校验失败")
        print(f"[2/4] 前 100 行正确，MCP 耗时 {ms:.0f} ms。", flush=True)
        found, ms = await tool("search_files", mode="stream", under=test.name, query="needle")
        if not found["matches"] or found["matches"][0]["byte_offset"] != 67108871:
            raise RuntimeError("尾部定位未完成，检查本机磁盘负载和扫描时间预算。")
        after, _ = await tool("read_file", path=test.name, offset=67108871, max_bytes=6)
        if after["content"] != "NeedLe":
            raise RuntimeError("按字节续读校验失败")
        print(f"[3/4] 命中末尾字节 67108871，MCP 搜索耗时 {ms:.0f} ms；续读正确。", flush=True)
        pending, _ = await tool("write_file", path="approval.txt", content="test")
        if pending["status"] != "pending" or (project / "approval.txt").exists():
            raise RuntimeError("审批前写入检查失败")
        native("approvals.decide", id=pending["id"], decision="deny")
        if (project / "approval.txt").exists() or native("dashboard.get")["activeCalls"]:
            raise RuntimeError("审批拒绝或任务清理检查失败")
        print("[4/4] 未批准的写入已拦截，拒绝后无文件落地，无残留活动任务。")


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    print("Gemini Bridge · 本机离线自检（不会启动公网隧道或覆盖现用安装）")
    try:
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent.parent) as tmp:
            asyncio.run(check(Path(tmp)))
    except Exception as exc:
        print("自检失败：", type(exc).__name__, str(exc) if isinstance(exc, RuntimeError) else "请检查本地环境。")
        raise SystemExit(1)
    print("全部通过。临时文件已清理。本次未验证浏览器配对和公网链路。")
