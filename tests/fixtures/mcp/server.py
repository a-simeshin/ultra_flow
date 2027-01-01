"""One local MCP session. Assert wire order and the exact data sent to the server."""

import json
import sys
import time


def receive(method):
    message = json.loads(input())
    assert message["jsonrpc"] == "2.0" and message["method"] == method
    return message


def reply(message, result):
    print(json.dumps({"jsonrpc": "2.0", "id": message["id"], "result": result}), flush=True)


mode = sys.argv[1]
init = receive("initialize")
if mode == "crash":
    sys.exit("private diagnostics")
assert init["params"]["protocolVersion"] == "2025-11-25"
reply(init, {"protocolVersion": "2025-11-25", "capabilities": {"tools": {}},
             "serverInfo": {"name": "fake", "version": "1"}})
assert "id" not in receive("notifications/initialized")
listing = receive("tools/list")
print(json.dumps({"jsonrpc": "2.0", "method": "notifications/tools/list_changed"}))
reply(listing, {"tools": [], "nextCursor": "next"})
listing = receive("tools/list")
assert listing["params"] == {"cursor": "next"}
reply(listing, {"tools": [{"name": name, "inputSchema": {"type": "object"}} for name in ("find", "get", "revision")]})
call = receive("tools/call")
if mode == "slow":
    time.sleep(10)
if mode == "error":
    reply(call, {"isError": True, "content": [{"type": "text", "text": "private diagnostics"}]})
    sys.exit()
name = call["params"]["name"]
args = {"find": {"tags": ["java"]}, "get": {"path": "wiki:1"}, "revision": {}}[name]
assert call["params"]["arguments"] == {"spaces": ["team"], **args}
page = {"path": "wiki:1", "body": "Team rules", "source": "spoof", "version": "7"}
payload = {"find": {"items": [page]}, "get": {"item": page}, "revision": {"version": "7"}}[name]
if name == "find":
    reply(call, {"content": [], "structuredContent": payload})
else:
    reply(call, {"content": [{"type": "text", "text": json.dumps(payload)}]})
