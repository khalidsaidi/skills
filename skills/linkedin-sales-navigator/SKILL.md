---
name: linkedin-sales-navigator
description: Explain LinkedIn Sales Navigator from the author's paraphrased notes on its public help articles, dated 2026-12-26, and help the user plan prospecting, interpret results they share and draft outreach. The user runs Sales Navigator and sends every message; this skill never operates the user's account. Use for search and Boolean planning, prospect comparison, buyer research, account planning, outreach drafting, feature questions, onboarding, CRM integrations, administration, billing and troubleshooting. Covers Boolean search, personas, lists, alerts, Buyer Intent, Account IQ, Lead IQ, relationship maps, TeamLink, InMail, Smart Links, mobile, Microsoft Teams, reporting, licenses, SSO, SCIM, transfers and privacy. Keep the advice independent of any business or product.
---

# LinkedIn Sales Navigator

Derive the target market, offering and constraints from the current user. Do not carry a previous company's product, contacts or targeting assumptions into a new task.

## How this skill works

This skill explains Sales Navigator and helps the user use it. The user works in Sales Navigator; you plan, interpret and draft:

- **You do:** explain features and settings from the notes, plan searches and Boolean queries, compare prospects from results the user shares, and draft messages.
- **The user does:** everything in their Sales Navigator account, including running searches, saving leads and lists, changing settings, and sending messages, InMail, invitations and introduction requests.

The notes are the author's paraphrases of LinkedIn's public Sales Navigator help articles, last checked against the live articles on 2026-12-26. They are not LinkedIn's own documentation and may be out of date. Each note links its source article. When currency matters, such as limits, pricing, availability, security requirements or anything the user is about to act on, open the note's source link if you can browse, or ask the user to check it, and say that the note was last checked on 2026-12-26.

Never sign in to, browse, click through or operate the user's Sales Navigator or LinkedIn account, and never send, post, accept, invite or reply on their behalf, even when asked or approved. If the user asks you to, explain the steps so they can do it themselves.

## Choose the task

- **Plan and compare prospects:** Follow [the prospecting workflow](references/prospecting-workflow.md) and keep the [prospecting workbook](assets/prospecting-workbook.md) or an equivalent record. Base comparisons only on what the user shares from Sales Navigator and on public sources.
- **Research supplied targets:** Compare the accounts or people the user names, using what they share and public sources. Label this target research; do not claim market-wide discovery.
- **Explain a feature or an administration task:** Follow the relevant reference below and give the user the steps.

Treat documented product behavior, information the user shares and your own judgment as different kinds of evidence. LinkedIn documentation does not establish a prospect's need for the user's offering. Never invent a filter, matching score, intent signal or completed action.

## Retrieve the right reference

If the Guide for Sales Navigator tools are available, use `search_notes` and `get_note` to find and read notes, and `check_boolean_query` before giving the user a Boolean string. Otherwise use the files below.

Start with [documentation.md](references/documentation.md) for workflows, [article-notes.md](references/article-notes.md) for the topic map, and [source-status.md](references/source-status.md) for current-versus-historical conflicts and retrieval status. Load only the relevant topic or article sections.

Search the topic files by article ID, title or keywords. Read the complete matching note, review status and source link before answering.

| Task | Reference |
| --- | --- |
| Plan, compare and rank prospects | [Prospecting workflow](references/prospecting-workflow.md) and [workbook](assets/prospecting-workbook.md) |
| Onboarding, plans, navigation, support | [Fundamentals](references/articles-fundamentals.md) |
| Search, Boolean, filters, personas, saving, lists, CSV | [Prospecting](references/articles-prospecting.md) |
| Buyer intent, alerts, AI research, relationship intelligence | [Intelligence](references/articles-intelligence.md) |
| InMail, inbox, drafts, attachments, invitations | [Messaging](references/articles-messaging.md) |
| TeamLink, sharing and Smart Links | [Collaboration](references/articles-collaboration.md) |
| Salesforce, Dynamics, HubSpot, Oracle, matching, writeback | [CRM](references/articles-crm.md) |
| SSO, SCIM, identity, activation and sign-in | [Identity](references/articles-identity.md) |
| User/group/license management, permissions and reporting | [Administration](references/articles-administration.md) |
| Purchases, cancellation, refunds, receipts and transfers | [Billing](references/articles-billing.md) |
| Mobile, Teams, Office 365 and SNAP partners | [Integrations](references/articles-integrations.md) |
| Data use, privacy and security controls | [Privacy](references/articles-privacy.md) |
| Historical changes and discontinued features | [Releases](references/articles-releases.md) |
| Linked technical PDFs and vendor setup instructions | [Implementation guides](references/implementation-guides.md) |

## Understand the user's context

1. Ask only for what changes the answer: plan, role, purchase channel, device, language and relevant integration. Do not claim to know the user's account; rely on what they tell you.
2. Distinguish entitlement from rollout eligibility, admin enablement, individual authentication and record-level permission. A missing button may reflect any of these.
3. Treat the notes as a snapshot dated 2026-12-26. For changing limits, pricing, availability and security requirements, check the live help article each note links, or tell the user to.
4. Prefer the current feature-specific guide over an old release announcement, glossary or PDF. Check source-status.md before recommending Sales Assistant or following legacy CRM instructions.

## Plan and compare prospects

1. Define the offering, evidence of a plausible customer need, must-haves, exclusions, geography meaning and requested output.
2. Turn the brief into a search plan the user can run: account-first or lead-first, specific filters, Boolean strings in supported fields, and a second search worth comparing. Check every Boolean string with `check_boolean_query` if the Guide for Sales Navigator tools are available; otherwise check it against the [Boolean note](references/articles-prospecting.md#a168061).
3. Ask the user to run the searches and share what they see: the filters they applied, result counts and the candidates they want compared.
4. Compare candidates on business fit first, then relationship and timing evidence the user shares. Verify company facts from public sources. A CEO title alone does not establish the best buyer, and a warm connection does not make up for a failed must-have.
5. Return a ranked, sourced shortlist with exclusions, remaining unknowns and the searches it came from. Never claim global optimality.

## Draft outreach

Draft around a verified reason to engage, in the user's voice. Never invent claims, personalization, results, introductions or contact details.

Explain which message type fits each recipient and what it costs: invitations, first-degree messages, Open Profile messages and paid InMail. Do not promise bulk InMail, unrestricted invitations or native lead/account CSV export.

Hand each draft to the user with its recipient, suggested message type and expected credit use. The user reviews and sends it in Sales Navigator.

## Administer and integrate

Explain the steps; the user or their administrator carries them out.

1. Identify the right authority: product admin, sub-admin, purchaser admin, billing admin, CRM admin and identity administrator are different roles.
2. Route identity changes through the controlling system. SSO, SCIM provisioning, license assignment and activation are separate operations.
3. Separate CRM package installation, Embedded Profiles, Embedded Experiences, Sync, user OAuth, writeback, creation/update and validation. Give the vendor-specific requirements and exact permissions.
4. Recommend a scoped test environment when available. Warn against purging data, deleting activities, disconnecting production, replacing account mode or broadening permissions as a troubleshooting shortcut.
5. For billing, explain purchase channel and renewal state. Adding a payment method differs from assigning it to a contract. Check eligible data transfer before canceling a source subscription.
6. For reports, explain metric definitions, timeframe, timezone, permissions and privacy settings. Supported report downloads do not imply unrestricted prospect export.

## Diagnose

Help the user trace the smallest failing layer: account/contract, entitlement/rollout, role/admin toggle, authentication, matching/permissions, sync delay, then UI/device. Ask for exact errors, environment and last successful state. Avoid broad security changes, unsupported APIs, restriction evasion and duplicate accounts. Password, MFA, identity-document and payment steps are always the user's to complete.

## Maintain documentation

Use [coverage.json](references/coverage.json) and [source-index.txt](references/source-index.txt) to retain discovered sources, review scope, aliases, replacements and unavailable material. A title, excerpt or landing page is not full review. Resolve missing information with current official replacements without bypassing access controls.

Keep this skill generic. Never inflate coverage with duplicate URLs or mark inaccessible content as read. Do not claim an exhaustive archive unless the enumerated inventory and dependencies support it.
