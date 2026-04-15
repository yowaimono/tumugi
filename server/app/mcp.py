import asyncio
import json
import os
from dataclasses import dataclass
from typing import Any

from .agent import Tool


@dataclass(frozen=True)
class McpServerSpec:
    name: str
    command: str
    args: list[str]
    env: dict[str, str]


class McpProtocolError(RuntimeError):
    pass


class McpServerClient:
    def __init__(self, spec: McpServerSpec) -> None:
        self.spec = spec
        self._proc: asyncio.subprocess.Process | None = None
        self._reader_task: asyncio.Task[None] | None = None
        self._next_id = 1
        self._pending: dict[int, asyncio.Future[dict[str, Any]]] = {}
        self._write_lock = asyncio.Lock()

    async def start(self) -> None:
        if self._proc is not None:
            return

        env = os.environ.copy()
        env.update(self.spec.env)

        self._proc = await asyncio.create_subprocess_exec(
            self.spec.command,
            *self.spec.args,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env,
        )

        if self._proc.stdin is None or self._proc.stdout is None:
            raise McpProtocolError("MCP server process missing stdin/stdout")

        self._reader_task = asyncio.create_task(self._reader_loop())

        init_result = await self.request(
            "initialize",
            {
                "protocolVersion": "2025-11-25",
                "capabilities": {},
                "clientInfo": {
                    "name": "tumugi",
                    "version": "0.1.0",
                },
            },
        )
        _ = init_result

        await self.notify("notifications/initialized")

    async def close(self) -> None:
        proc = self._proc
        self._proc = None

        if self._reader_task is not None:
            self._reader_task.cancel()
            try:
                await self._reader_task
            except Exception:
                pass
            self._reader_task = None

        for fut in list(self._pending.values()):
            if not fut.done():
                fut.cancel()
        self._pending.clear()

        if proc is None:
            return

        try:
            if proc.stdin:
                proc.stdin.close()
        except Exception:
            pass

        try:
            proc.terminate()
        except Exception:
            pass

    async def _reader_loop(self) -> None:
        assert self._proc is not None
        assert self._proc.stdout is not None

        while True:
            line = await self._proc.stdout.readline()
            if not line:
                return
            raw = line.decode("utf-8", errors="replace").strip()
            if not raw:
                continue

            try:
                msg = json.loads(raw)
            except Exception:
                continue

            msg_id = msg.get("id")
            if msg_id is None:
                continue

            fut = self._pending.pop(int(msg_id), None)
            if fut is None or fut.done():
                continue

            fut.set_result(msg)

    async def _write_json(self, payload: dict[str, Any]) -> None:
        if self._proc is None or self._proc.stdin is None:
            raise McpProtocolError("MCP server is not started")

        data = json.dumps(payload, ensure_ascii=False)
        if "\n" in data:
            raise McpProtocolError("MCP messages must not contain newlines")

        async with self._write_lock:
            self._proc.stdin.write((data + "\n").encode("utf-8"))
            await self._proc.stdin.drain()

    async def request(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        req_id = self._next_id
        self._next_id += 1

        fut: asyncio.Future[dict[str, Any]] = asyncio.get_running_loop().create_future()
        self._pending[req_id] = fut

        payload: dict[str, Any] = {"jsonrpc": "2.0", "id": req_id, "method": method}
        if params is not None:
            payload["params"] = params

        await self._write_json(payload)

        msg = await fut
        if "error" in msg:
            raise McpProtocolError(str(msg["error"]))
        if "result" not in msg:
            raise McpProtocolError("Missing result in MCP response")
        return msg["result"]

    async def notify(self, method: str, params: dict[str, Any] | None = None) -> None:
        payload: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            payload["params"] = params
        await self._write_json(payload)

    async def list_tools(self) -> list[dict[str, Any]]:
        tools: list[dict[str, Any]] = []
        cursor: str | None = None
        while True:
            params = {"cursor": cursor} if cursor else None
            result = await self.request("tools/list", params)
            page_tools = result.get("tools") or []
            if isinstance(page_tools, list):
                tools.extend([t for t in page_tools if isinstance(t, dict)])

            cursor = result.get("nextCursor")
            if not cursor:
                break
        return tools

    async def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        params: dict[str, Any] = {"name": name}
        if arguments is not None:
            params["arguments"] = arguments
        return await self.request("tools/call", params)


class McpManager:
    def __init__(self, servers: list[McpServerSpec]) -> None:
        self.servers = servers
        self.clients: dict[str, McpServerClient] = {}
        self._tools_cache: dict[str, list[dict[str, Any]]] = {}

    @staticmethod
    def parse_servers_json(value: str) -> list[McpServerSpec]:
        if not value:
            return []
        try:
            obj = json.loads(value)
        except Exception:
            return []
        if not isinstance(obj, list):
            return []

        specs: list[McpServerSpec] = []
        for item in obj:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "").strip()
            cmd = str(item.get("command") or "").strip()
            args = item.get("args")
            env = item.get("env")
            if not name or not cmd:
                continue
            if not isinstance(args, list):
                args = []
            if not isinstance(env, dict):
                env = {}
            specs.append(
                McpServerSpec(
                    name=name,
                    command=cmd,
                    args=[str(a) for a in args],
                    env={str(k): str(v) for k, v in env.items()},
                )
            )
        return specs

    async def start(self) -> None:
        for spec in self.servers:
            client = McpServerClient(spec)
            await client.start()
            self.clients[spec.name] = client
            self._tools_cache[spec.name] = await client.list_tools()

    async def close(self) -> None:
        for client in list(self.clients.values()):
            try:
                await client.close()
            except Exception:
                pass
        self.clients.clear()
        self._tools_cache.clear()

    def to_agent_tools(self) -> list[Tool]:
        tools: list[Tool] = []

        for server_name, tool_defs in self._tools_cache.items():
            client = self.clients.get(server_name)
            if client is None:
                continue

            for t in tool_defs:
                tool_name = t.get("name")
                if not isinstance(tool_name, str) or not tool_name:
                    continue

                title = t.get("title")
                desc = t.get("description")
                human = title if isinstance(title, str) and title else tool_name
                details = desc if isinstance(desc, str) and desc else ""

                full_name = f"{server_name}.{tool_name}"

                async def _handler(args: dict[str, Any], *, _client=client, _tool=tool_name) -> str:
                    result = await _client.call_tool(_tool, args or None)

                    if isinstance(result.get("structuredContent"), dict):
                        return json.dumps(result["structuredContent"], ensure_ascii=False)

                    blocks = result.get("content")
                    if not isinstance(blocks, list):
                        return json.dumps(result, ensure_ascii=False)

                    texts: list[str] = []
                    for b in blocks:
                        if not isinstance(b, dict):
                            continue
                        if b.get("type") == "text" and isinstance(b.get("text"), str):
                            texts.append(b["text"])
                        else:
                            texts.append(json.dumps(b, ensure_ascii=False))

                    body = "\n".join([t for t in texts if t])
                    if result.get("isError"):
                        return f"MCP_TOOL_ERROR: {body}" if body else "MCP_TOOL_ERROR"
                    return body

                tools.append(
                    Tool(
                        name=full_name,
                        description=(human + (" - " + details if details else "")),
                        handler=_handler,
                    )
                )

        return tools
