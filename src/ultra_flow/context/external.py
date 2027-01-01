"""Read-only command and MCP bridges for corporate knowledge."""

import asyncio
import json
import math
import subprocess

from ultra_flow import __version__
from ultra_flow.modules.protocol import DEFAULT_TIMEOUT, CallError

MCP_VERSION = "2025-11-25"


def argv(value) -> list[str]:
    if not isinstance(value, list) or not value or not all(isinstance(a, str) for a in value):
        raise CallError("expected a non-empty argv list")
    return value


async def exchange(server, tool: str, arguments: dict) -> dict:
    def send(**message):
        server.stdin.write((json.dumps({"jsonrpc": "2.0", **message}) + "\n").encode())

    sequence = 0

    async def request(method, params):
        nonlocal sequence
        sequence += 1
        send(id=sequence, method=method, params=params)
        await server.stdin.drain()
        while line := await server.stdout.readline():
            reply = json.loads(line.decode())
            if not isinstance(reply, dict) or reply.get("jsonrpc") != "2.0":
                raise CallError("invalid MCP message")
            if "method" in reply and "id" not in reply:
                continue  # Server notification.
            if reply.get("id") != sequence or "error" in reply or not isinstance(reply.get("result"), dict):
                raise CallError(f"MCP {method} failed")
            return reply["result"]
        raise CallError(f"MCP server closed during {method}")

    info = await request("initialize", {
        "protocolVersion": MCP_VERSION, "capabilities": {},
        "clientInfo": {"name": "uf", "version": __version__},
    })
    if info["protocolVersion"] != MCP_VERSION or "tools" not in info["capabilities"]:
        raise CallError("unsupported MCP version or missing tools capability")
    send(method="notifications/initialized")
    params = {}
    while True:
        page = await request("tools/list", params)
        if any(entry["name"] == tool for entry in page["tools"]):
            break
        if not page.get("nextCursor"):
            raise CallError("configured MCP tool is unavailable")
        params = {"cursor": page["nextCursor"]}
    result = await request("tools/call", {"name": tool, "arguments": arguments})
    if result.get("isError"):
        raise CallError("MCP tool reported an error")
    if "structuredContent" in result:
        return result["structuredContent"]
    for block in result["content"]:
        if block["type"] == "text":
            return json.loads(block["text"])
    raise CallError("expected provider JSON in MCP tool result")


async def mcp(command, tool, arguments, timeout):
    async with asyncio.timeout(timeout):
        server = await asyncio.create_subprocess_exec(
            *command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            limit=8 * 1024 * 1024,
        )
        try:
            result = await exchange(server, tool, arguments)
            server.stdin.close()
            if await server.wait():
                raise CallError("MCP server exited unsuccessfully")
            return result
        finally:
            if server.returncode is None:
                server.kill()
                # Drain paused stdout so a large invalid frame cannot stall cleanup.
                while await server.stdout.read(65536):
                    pass
                await server.wait()


def normalize(result, operation, source):
    if not isinstance(result, dict):
        raise CallError("expected provider JSON object")
    if operation == "version":
        if not isinstance(result["version"], str):
            raise CallError("expected version string")
        return result
    if operation == "fetch":
        pages = [] if result["item"] is None else [result["item"]]
    else:
        pages = result["items"]
        if not isinstance(pages, list) or not isinstance(result.get("vocab", []), list):
            raise CallError("expected items and optional vocab lists")
    for item in pages:
        if not isinstance(item, dict) or not all(isinstance(item.get(k), str) for k in ("body", "path", "version")):
            raise CallError("expected page with body, path and version")
        if "topic" in item and not isinstance(item["topic"], str):
            raise CallError("expected topic string")
        item["source"] = source
    return result


def provide_external(layer: str, req: dict) -> dict:
    params = req.get("params", {})
    operation = req.get("operation", "search")
    if not params and operation == "search":
        return {"items": []}
    timeout = params.get("timeout", DEFAULT_TIMEOUT)
    try:
        if type(timeout) not in (int, float) or not math.isfinite(timeout) or timeout <= 0:
            raise CallError("expected a positive timeout")
        identifier = params["id"]
        spaces = params.get("spaces", [])
        if not isinstance(identifier, str) or not identifier or not isinstance(spaces, list) or not all(isinstance(s, str) for s in spaces):
            raise CallError("expected a provider id and a list of spaces")
        fields = {"search": ("tags", "text"), "fetch": ("path",), "version": ()}[operation]
        arguments = {"spaces": spaces, **{k: req[k] for k in fields if k in req}}
        if layer == "command":
            process = subprocess.run(
                argv(params[operation]), input=json.dumps(arguments), encoding="utf-8",
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=timeout, check=True,
            )
            result = json.loads(process.stdout)
        else:
            tool = params[operation]
            if not isinstance(tool, str) or not tool:
                raise CallError("expected an MCP tool name")
            result = asyncio.run(mcp(argv(params["command"]), tool, arguments, timeout))
        return normalize(result, operation, f"{layer}:{identifier}")
    except (TimeoutError, subprocess.TimeoutExpired):
        raise CallError(f"timed out after {timeout} s") from None
    except (OSError, subprocess.CalledProcessError, KeyError, TypeError, ValueError, RecursionError, OverflowError):
        raise CallError("invalid provider configuration, process failure or malformed response") from None
