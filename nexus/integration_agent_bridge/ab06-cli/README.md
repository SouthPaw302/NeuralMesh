# AB06 — Direct authorized CLI conversation

The current first-party successor to Gemini CLI is Google Antigravity CLI (`agy`). The version 1.6.4 Linux archive was fetched from Google's manifest endpoint and verified against SHA-512 before execution. See https://antigravity.google/docs/install/ and https://antigravity.google/docs/getting-started/?tab=cli.

The operator authorized `agy login --no-browser` in their browser; the CLI itself exchanged the one-time code and managed its own credentials. Never export or reuse OAuth credentials outside the official client, never commit auth data, and never bypass the client's permissions. Run in an isolated working directory and credential profile. The official client under Starter Quota completed two actual prompts, with the second using the returned conversation ID. No API key, Gmail or GitHub runner was used.

```sh
agy login --status
agy --no-server --sandbox --mode plan --print-timeout 60s --output-format json -p 'Your bounded prompt here'
# For continuation, pass the returned conversation_id through --conversation.
```

See `live-receipt.json` for sanitized test results. These qualify direct on-demand request/response and explicit conversation continuation, not unattended access after environment loss or the original consumer chat's memory. User confirmation and tool permissions still apply. No production update.
