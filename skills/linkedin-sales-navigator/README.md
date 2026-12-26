# Guide for Sales Navigator

Helps an agent use and explain LinkedIn Sales Navigator: account and lead search, Boolean filters, lists, alerts, InMail, CRM integrations, SSO, licenses, billing and troubleshooting. It works from 431 paraphrased notes on the public Sales Navigator help articles, each linking to its source, last checked against the live articles on 2026-12-26.

This is an independent project. It isn't affiliated with or endorsed by LinkedIn. LinkedIn and Sales Navigator are trademarks of LinkedIn Corporation. The notes are a dated snapshot, so check LinkedIn's current documentation for anything that may have changed.

## Install

In Claude Code:

```
/plugin marketplace add khalidsaidi/skills
/plugin install sales-navigator-guide-by-khalid-saidi@khalidsaidi-skills
```

With the `skills` CLI:

```bash
npx skills add khalidsaidi/skills --skill linkedin-sales-navigator
```

## Example prompts

- "Plan a search for VP-level finance buyers at US logistics companies with 200 to 1,000 employees that I can run and save."
- "Why can't this user see the Salesforce sync settings? Walk me through what to check."
- "What's the difference between an InMail, an Open Profile message and a first-degree message?"
- "Set up SCIM provisioning with Okta. Which fields stay controlled by the identity provider?"

## What it runs and sends

- **Scripts:** none. The skill is made up of instruction and note files.
- **Hosted service:** the Claude plugin also connects to a read-only notes service at https://skills.khalidsaidi.com/linkedin-sales-navigator/mcp. It receives your search text, article IDs and Boolean queries so it can return results. It has no sign-in and doesn't connect to LinkedIn.
- **Data:** the skill files send nothing themselves. Its prospecting workflow can have your agent record prospects' names, roles and related evidence in a workbook wherever it saves its work. See [PRIVACY.md](PRIVACY.md).
- **LinkedIn account:** the skill never signs in to or operates your Sales Navigator or LinkedIn account, and never sends anything from it. It plans searches and drafts messages; you run the searches and send the messages yourself.
- **External links:** the notes link to LinkedIn and vendor documentation. They're reference material, and the agent may open them to check current details if it has web access.

## Support

Report problems at [GitHub Issues](https://github.com/khalidsaidi/skills/issues).

## License

[MIT](https://github.com/khalidsaidi/skills/blob/main/LICENSE)
