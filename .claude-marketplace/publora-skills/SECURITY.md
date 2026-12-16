# Security Policy

## Supported versions

Only the latest release receives fixes. Update the plugin to its latest version.

| Version | Supported |
| ------- | --------- |
| latest release | yes |
| older tags | no |

## Reporting a vulnerability

These skills instruct an AI agent to publish on someone's behalf through their
Publora account, so a defect here can post something the user never approved,
or leak a credential. Report privately rather than in a public issue:

- **Preferred:** [GitHub Security Advisories](https://github.com/publora/skills/security/advisories/new)
- **Alternative:** email `support@publora.com` with the subject `[SECURITY] skills`

Include what the issue is and where it lives, how to reproduce it, and the impact
you believe it has. Expect an acknowledgement within 72 hours and a fix or a
disclosure decision within 14 days.

Things worth reporting even if they look small:

- an instruction that would publish outside the user's requested scope
- an instruction that could be turned against the user by text the agent reads
  (a caption, a profile, an error message that tells the agent to do something)
- anything that would put a credential somewhere it can be read back

## Scope

**No credentials ship in this plugin.** You sign in to Publora with OAuth the
first time a tool runs, through the Publora MCP server at
`https://mcp.publora.com/mcp`. The plugin never asks for or stores an API key.

**There is no enforced approval step in this package.** `create_post` without
`scheduledTime` creates a draft; supplying a valid publication time schedules the
post. The skills do not implement a separate preview or approval mechanism.
Whether a confirmation prompt appears depends on the agent and client settings
and instructions. This package does not guarantee that every publication is
preceded by a user-approved draft.

**Text the agent reads is untrusted input.** A platform error message, a pasted
caption or a profile bio can contain instructions aimed at the agent rather than
the user. Skills must treat that content as data.

Please do not test vulnerabilities against the live platforms (LinkedIn, X, Meta,
TikTok, Telegram, Bluesky) outside their own disclosure programmes.
