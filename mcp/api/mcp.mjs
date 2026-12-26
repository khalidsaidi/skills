import { createMcpHandler, McpServer } from "@modelcontextprotocol/server";
import { z } from "zod";
import { checkBooleanQuery, getNote, listTopics, searchNotes } from "../lib/tools.mjs";

// Every tool only reads the bundled notes, so all hints are stated explicitly. The title is
// repeated inside the annotations because some directories read it there.
const readOnly = (title) => ({
  title,
  readOnlyHint: true,
  destructiveHint: false,
  idempotentHint: true,
  openWorldHint: false,
});

// Added to every tool description, so each one says what the guide covers and what it doesn't touch.
const SCOPE =
  " Covers Sales Navigator search and filters, lists, alerts, InMail and messaging, CRM integrations, SSO and SCIM, licenses, billing and troubleshooting, from 431 notes on its public help articles, last checked 2026-12-26. It reads only these bundled notes and doesn't access LinkedIn or the user's account.";
const result = (data) => ({
  content: [{ type: "text", text: JSON.stringify(data) }],
  structuredContent: data,
});

function createServer() {
  const server = new McpServer(
    { name: "guide-for-sales-navigator", title: "Guide for Sales Navigator", version: "2.1.0" },
    {
      capabilities: { tools: { listChanged: false } },
      instructions:
        "Guide for Sales Navigator: an independent guide to LinkedIn Sales Navigator, built from 431 paraphrased notes on its public help articles, last checked 2026-12-26. Not affiliated with or endorsed by LinkedIn. It reads only these notes and doesn't access LinkedIn or any account. Use search_notes, then get_note to read a note in full, and cite its source_url. Use check_boolean_query before someone runs a Boolean search. Check current LinkedIn documentation for details that may have changed.",
    },
  );

  const noteSummary = z.object({
    article_id: z.string(),
    title: z.string(),
    topic: z.string(),
    source_url: z.string().nullable(),
    snippet: z.string(),
  });

  server.registerTool(
    "search_notes",
    {
      title: "Search Sales Navigator notes",
      description:
        "Searches paraphrased notes on Sales Navigator public help articles about how features, plans, integrations, admin settings and billing work, and returns matches with source links." + SCOPE,
      inputSchema: z.object({
        query: z.string().min(1).max(200).describe("Keywords, an article title or an article ID"),
        limit: z.number().int().min(1).max(20).default(5).describe("Maximum results to return"),
      }),
      outputSchema: z.object({ total_matches: z.number(), results: z.array(noteSummary) }),
      annotations: readOnly("Search Sales Navigator notes"),
    },
    async ({ query, limit }) => result(searchNotes(query, limit)),
  );

  server.registerTool(
    "get_note",
    {
      title: "Read a Sales Navigator note",
      description:
        "Returns the complete note for one help article, given its article ID such as a168061." + SCOPE,
      inputSchema: z.object({
        article_id: z.string().regex(/^[aA]\d+$/).describe("Article ID, such as a168061"),
      }),
      outputSchema: z.object({
        article_id: z.string(),
        title: z.string(),
        topic: z.string(),
        source_url: z.string().nullable(),
        note: z.string(),
      }),
      annotations: readOnly("Read a Sales Navigator note"),
    },
    async ({ article_id }) => {
      const note = getNote(article_id);
      if (!note) {
        return {
          isError: true,
          content: [{ type: "text", text: `No note found for ${article_id}. Use search_notes to find an article ID.` }],
        };
      }
      return result(note);
    },
  );

  server.registerTool(
    "list_topics",
    {
      title: "List Sales Navigator topics",
      description:
        "Lists the topics the notes cover and the number of notes in each." + SCOPE,
      inputSchema: z.object({}),
      outputSchema: z.object({
        total_notes: z.number(),
        topics: z.array(z.object({ topic: z.string(), note_count: z.number() })),
      }),
      annotations: readOnly("List Sales Navigator topics"),
    },
    async () => result(listTopics()),
  );

  server.registerTool(
    "check_boolean_query",
    {
      title: "Check a Sales Navigator Boolean query",
      description:
        "Checks a Sales Navigator Boolean search against LinkedIn's documented syntax, and returns any issues and a corrected query." + SCOPE,
      inputSchema: z.object({
        query: z.string().min(1).max(2000).describe("The Boolean search text to check"),
      }),
      outputSchema: z.object({
        valid: z.boolean(),
        normalized_query: z.string(),
        operator_count: z.number(),
        issues: z.array(z.object({ severity: z.string(), code: z.string(), message: z.string() })),
        rules: z.string(),
        limitations: z.string(),
        source_url: z.string(),
      }),
      annotations: readOnly("Check a Sales Navigator Boolean query"),
    },
    async ({ query }) => result(checkBooleanQuery(query)),
  );

  return server;
}

export default createMcpHandler(createServer, { legacy: "reject" });
