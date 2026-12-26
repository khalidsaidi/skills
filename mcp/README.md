# Sales Navigator notes service

A read-only [MCP](https://modelcontextprotocol.io) server over the [`linkedin-sales-navigator`](../skills/linkedin-sales-navigator) skill's notes. It's independent and isn't affiliated with or endorsed by LinkedIn. It doesn't access LinkedIn or any account.

Connect to [the hosted service](https://skills.khalidsaidi.com/linkedin-sales-navigator/mcp) using Streamable HTTP and MCP revision `2026-07-28`. The server supports direct discovery with `server/discover` and requires no sign-in.

| Tool | Does |
| --- | --- |
| `search_notes` | Searches the notes and returns matches with source links |
| `get_note` | Returns the complete note for an article |
| `list_topics` | Lists the topics and how many notes each has |
| `check_boolean_query` | Checks a Boolean search against LinkedIn's documented syntax and returns a corrected query |

## Develop

```bash
npm install
npm test
```

`npm run notes` builds `lib/notes.json` from the skill's notes. Run it before deploying.

## Recheck the notes against LinkedIn

```bash
python3 -I scripts/fetch_articles.py ../skills/linkedin-sales-navigator/references/source-index.txt /tmp/sn
python3 -I scripts/fetch_topics.py ../skills/linkedin-sales-navigator/references/coverage.json /tmp/sn/topics.json
```

`fetch_articles.py` saves each article's text and writes `meta.jsonl` with a `sha256` per article. An article changed if its hash differs from `content_sha256` in `coverage.json`. `fetch_topics.py` lists articles added to or removed from the topic indexes. Rewrite the affected notes as paraphrases, then update `source-index.txt`, `coverage.json` and the review dates.

See the [privacy policy](PRIVACY.md).
