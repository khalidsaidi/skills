import assert from "node:assert/strict";
import { test } from "node:test";
import mcp from "./api/mcp.mjs";

const endpoint = "https://skills.khalidsaidi.com/linkedin-sales-navigator/mcp";
const protocol = "2026-07-28";
const clientInfo = { name: "transport-test", version: "1.0.0" };
const jsonHeaders = {
  accept: "application/json, text/event-stream",
  "content-type": "application/json",
};

async function rpc(method, args = {}) {
  const headers = {
    ...jsonHeaders,
    "mcp-protocol-version": protocol,
    "mcp-method": method,
  };
  if (method === "tools/call") headers["mcp-name"] = args.name;
  const params = {
    ...args,
    _meta: {
      "io.modelcontextprotocol/protocolVersion": protocol,
      "io.modelcontextprotocol/clientInfo": clientInfo,
      "io.modelcontextprotocol/clientCapabilities": {},
    },
  };
  const response = await mcp.fetch(new Request(endpoint, {
    method: "POST",
    headers,
    body: JSON.stringify({ jsonrpc: "2.0", id: 1, method, params }),
  }));
  assert.equal(response.status, 200);
  assert.match(response.headers.get("content-type"), /^application\/json/);
  const { error, result } = await response.json();
  assert.equal(error, undefined);
  return result;
}

test("modern clients can discover the server directly without a change notification stream", async () => {
  const discovery = await rpc("server/discover");
  assert.deepEqual(discovery.supportedVersions, [protocol]);
  assert.equal(discovery.capabilities.tools.listChanged, false);
});

test("legacy initialization is rejected with the supported protocol version", async () => {
  const response = await mcp.fetch(new Request(endpoint, {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify({
      jsonrpc: "2.0",
      id: 1,
      method: "initialize",
      params: { protocolVersion: "2025-11-25", clientInfo, capabilities: {} },
    }),
  }));
  assert.equal(response.status, 400);
  const { error } = await response.json();
  assert.equal(error.code, -32022);
  assert.deepEqual(error.data.supported, [protocol]);
});

test("the endpoint rejects a GET event stream", async () => {
  const stream = await mcp.fetch(new Request(endpoint, { headers: { accept: "text/event-stream" } }));
  assert.equal(stream.status, 405);
  assert.equal(stream.headers.get("allow"), "POST");
});

test("all four tools work over the current MCP protocol", async () => {
  const { tools } = await rpc("tools/list");
  assert.deepEqual(tools.map(tool => tool.name).sort(), [
    "check_boolean_query", "get_note", "list_topics", "search_notes",
  ]);
  assert.ok(tools.every(tool => tool.annotations.readOnlyHint));

  const call = async (name, args) => {
    const result = await rpc("tools/call", { name, arguments: args });
    assert.equal(result.isError, undefined);
    assert.deepEqual(JSON.parse(result.content[0].text), result.structuredContent);
    return result.structuredContent;
  };
  const search = await call("search_notes", { query: "a168061" });
  assert.equal(search.results[0].article_id, "a168061");
  const note = await call("get_note", { article_id: "a168061" });
  assert.equal(note.source_url, search.results[0].source_url);
  assert.equal((await call("list_topics", {})).total_notes, 421);
  assert.equal((await call("check_boolean_query", { query: "manager AND finance" })).valid, true);
});
