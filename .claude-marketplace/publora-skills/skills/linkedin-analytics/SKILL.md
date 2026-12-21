---
name: linkedin-analytics
description: Analyze LinkedIn performance and manage engagement through Publora. Use when the user asks how a LinkedIn post or account performed (impressions, reach, reactions, comments, reshares, follower growth) or wants to react, comment, reshare or resolve an @mention. Not for creating posts (use linkedin-post).
---

# LinkedIn Analytics

React to, comment on and reshare LinkedIn posts, and resolve @mentions, with the
Publora MCP tools. LinkedIn statistics (impressions, reach, follower growth) are
not available through this plugin: on plans that include analytics they are
shown in the [Publora Dashboard](https://app.publora.com/dashboard).

## Prerequisites

**Plans:** Reactions, comments and reshares work on the free Starter plan. The @mention directory (`linkedin_list_mentionables`) needs a paid plan. Profile-link lookup (`linkedin_person_lookup`) needs a paid plan or trial and a LinkedIn Page connected to Publora, and LinkedIn statistics need a plan that includes analytics. Current limits and pricing: [publora.com/pricing](https://publora.com/pricing).

### Getting Started

1. **Create account** at [publora.com/register](https://publora.com/register) (free)
2. **Connect LinkedIn** via OAuth in [Publora Dashboard](https://app.publora.com/dashboard)
3. **Sign in to Publora** when Claude asks, the first time a Publora tool runs.
   The plugin brings its own connection, so there is nothing to set up. If
   Publora ends up connected twice, keep only one connection; do not remove a
   connection, delete credentials or disconnect social accounts automatically.

**Platform ID Format:** `linkedin-{id}` where `{id}` comes from `list_connections`.

Example IDs: `linkedin-Tz9W5i6ZYG`, `linkedin-abc123xyz`

📖 **Full API documentation:** [docs.publora.com](https://docs.publora.com)

## Statistics

LinkedIn statistics are not exposed as MCP tools, so this plugin cannot fetch
them. When the user asks how a LinkedIn post or account performed, say so and
point them to the [Publora Dashboard](https://app.publora.com/dashboard), which
shows them on plans that include analytics. Do not ask the user for an API key.

## Engagement Tools

### linkedin_create_reaction
React to a LinkedIn post.

**Parameters:**
- `postedId`: LinkedIn post URN (`urn:li:activity:`, `urn:li:share:` or `urn:li:ugcPost:`)
- `platformId`: Platform connection ID
- `reactionType`: One of the following:

| Type | Description |
|------|-------------|
| `LIKE` | Standard thumbs up |
| `PRAISE` | Clapping hands / applause |
| `EMPATHY` | Heart / love |
| `INTEREST` | Lightbulb / insightful |
| `APPRECIATION` | Supportive |
| `ENTERTAINMENT` | Funny / laughing |

### linkedin_delete_reaction
Remove your reaction from a post.

**Parameters:**
- `postedId`: LinkedIn post URN (`urn:li:activity:`, `urn:li:share:` or `urn:li:ugcPost:`)
- `platformId`: Platform connection ID

### linkedin_create_comment
Post a comment on a LinkedIn post (max 1,250 characters).

**Parameters:**
- `postedId`: LinkedIn post URN (`urn:li:activity:`, `urn:li:share:` or `urn:li:ugcPost:`)
- `platformId`: Platform connection ID
- `message`: Comment text (max 1,250 characters)
- `parentComment` (optional): Comment URN for nested replies

### linkedin_delete_comment
Remove a comment you made.

**Parameters:**
- `postedId`: LinkedIn post URN (`urn:li:activity:`, `urn:li:share:` or `urn:li:ugcPost:`)
- `commentId`: Comment URN or numeric ID
- `platformId`: Platform connection ID

### linkedin_create_reshare
Reshare an existing post, with optional commentary.

**Parameters:**
- `platformId`: platform connection ID
- `parent`: the post to reshare, as a **share URN** (`urn:li:share:...` or `urn:li:ugcPost:...`). Note the name: this tool takes `parent`, not `postedId` like the reaction and comment tools.
- `commentary` (optional): your text above the reshare, up to 3,000 characters
- `visibility` (optional): `PUBLIC` or `CONNECTIONS`, default `PUBLIC`. `CONNECTIONS` is for personal accounts.

Note: a LinkedIn feed URL carries an `activity` id, which is not always the same as the share id. Use the `postedId` returned by `get_post`, not a hand-converted activity id.

### linkedin_list_mentionables
Resolve names to the URNs that @mentions need, so you never hand-write a member id.

**Parameters:**
- `platformId` (optional): the LinkedIn connection the post will come from, from `list_connections`, so the person ids work for that connection
- `q` (optional): the name to search for
- `limit` (optional): how many results to return, 1-100, default 25

On the free Starter plan this tool returns `403 UPGRADE_REQUIRED`.

### linkedin_person_lookup
Turn a public profile link (`linkedin.com/in/<name>`) into a ready mention token, for people who never engaged with your Page. The lookup runs through the user's own connected LinkedIn Page.

**Parameters:**
- `platformId` (required): the LinkedIn Page's connection, or the personal profile of the member who connected that Page, from `list_connections`
- `profileUrl` (required): the public profile link. Links with an internal id (`/in/ACoA…`) are refused.

Paste `person.mention` into LinkedIn post text exactly as returned, not into comments. A `null` mention means the person cannot be mentioned: never build a token yourself. Each LinkedIn account has a daily allowance, shown in `allowance`. A profile LinkedIn did not find still spends one, so do not repeat a lookup that failed. On `PAID_PLAN_REQUIRED`, `NO_PAGE_AVAILABLE`, `NOT_PAGE_ADMIN` or a reconnect code, show the message to the user and wait. On `LINKEDIN_RATE_LIMITED`, wait for `retryAfter` seconds.

## Example Prompts

### Engagement Campaign
```
React with PRAISE to my colleague's post about their promotion (urn:li:share:123456) and add a congratulatory comment.
```

## Important Notes

1. **URN formats**: Reactions and comments accept `urn:li:activity:<id>`, `urn:li:share:<id>` or `urn:li:ugcPost:<id>`. From a post URL, keep its activity id as `urn:li:activity:<id>`; never swap the prefix by hand. A reshare `parent` needs a share or ugcPost URN: use the `postedId` from `get_post`.

2. **Daily limits**: Publora gives comments and reactions separate daily budgets that reset at 00:00 UTC. Every sent attempt counts, failed ones too. On `429 LINKEDIN_DAILY_LIMIT_REACHED`, stop and wait until the returned `retryAt`; do not retry in a loop.

## Troubleshooting

| Error | Cause | Solution |
|-------|-------|----------|
| "Platform ID not found" | Invalid connection ID | Call `list_connections` to get valid IDs |
| "Post not found" | Wrong or hand-converted URN | Use the `postedId` from `get_post`, or the activity URN from the post URL unchanged |
| 429 `LINKEDIN_DAILY_LIMIT_REACHED` | Daily comment or reaction budget used up | Wait until `retryAt`; retrying sooner spends more of the budget |
| "message cannot exceed 1250 characters" | Comment too long | Shorten comment to under 1,250 chars |
