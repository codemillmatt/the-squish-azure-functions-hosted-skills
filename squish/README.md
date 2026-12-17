# The Squish: triage unhappy customers with your own code

This is the part of the blog I actually got excited about.

You run a store with, let's say, *unreliable* shipping. You already have code that processes returns, refunds shipping, exchanges items, escalates tickets, and updates tickets. The hard part was never doing those things. The hard part is reading a message like this and knowing which one to do:

> "Everything in the order is fine. But it wasn't delivered until Monday and I paid extra to get it on Friday. Can I get that back?"

versus this:

> "Everything in the order is fine. But it wasn't delivered until Monday and I paid extra to get it on Friday. Can I send them back?"

One word apart. The first one wants the shipping money back (`process_shipping_refund`). The second one wants to return the items (`process_return`). Try writing an `if` statement for that.

This Function App also serves the [weather HTTP skill](weather.md). Both skills share one host and model configuration.

## What's going on

| File | What it does |
|---|---|
| `squish.agent.md` | The instructions from the blog, word for word. The frontmatter sets up a `queue_trigger` on `support-tickets`, enables MCP, and disables `web_request` for this skill. |
| `weather.agent.md` | Handles `POST /api/weather` using `web_request`. It doesn't use MCP. |
| `mcp.json` | Tells the runtime where the store's MCP server lives. The URL comes from the `SQUISH_MCP_URL` app setting. |
| `agents.config.yaml` | Sets the shared timeout and limits `web_request` to weather APIs. |
| `host.json` | Loads the queue binding extension and keeps message encoding set to `none`, so you can drop plain JSON on the queue. |
| `function_app.py` | Registers both skills in the same Functions host. |
| `sample-messages/` | The two near-identical messages from the blog, plus a vague one that should get escalated. |

When a message lands on `support-tickets`:

1. The queue trigger fires and Functions passes in the message: a `ticket_id` and a `customer_message`.
2. The runtime gives the LLM the instructions from `squish.agent.md` plus the message.
3. The runtime connects to the MCP server in `mcp.json` and lists its tools. The LLM sees each tool's **name, description, and parameter descriptions**, all in plain language.
4. The LLM reads the customer's message, works out what they actually *want*, and picks the matching tool. For example, `process_shipping_refund` with the `ticket_id` and a reason.
5. The tool calls the same store service as the existing .NET minimal API and returns a result. The instructions tell the LLM to trust that result, not its own idea of store policy. The API and its business logic do not need to know about the LLM.
6. The LLM writes a reply and calls `update_ticket_info`, which drops the ticket update on the `ticket-updates` queue.
7. If the message could mean two things, or nothing fits, it calls `escalate_ticket` and a human takes it from there.

Functions gives you the event plumbing and the scale. The LLM handles the squishy part. Your code does the deterministic part. Everybody stays in their lane.

## Run it

### With the Hosted Skills canvas (recommended)

Follow the [canvas walkthrough](../README.md) to prepare this folder, start the store first, and run both skills. Select **HTTP** for Weather or **Queue** for The Squish. For the queue demo, use the [Azure CLI commands](../README.md#5-send-the-squish-a-support-ticket) to send plain JSON directly to `support-tickets`.

### By hand

Stop the canvas host if it's running. Start [Azurite](https://learn.microsoft.com/azure/storage/common/storage-use-azurite) in a separate terminal with `npx azurite --silent --location .azurite` if it isn't already running. For the queue demo, [start the store](../squish-mcp-dotnet/README.md#run-it) and check that `SQUISH_MCP_URL` is `http://localhost:7073/mcp`.

If you've already completed the [Foundry setup](../README.md#2-get-the-sample-and-connect-to-foundry), run `cd squish`, `source .venv/bin/activate`, then `func start` from the repo root. Otherwise:

```bash
cd squish
test -f local.settings.json || cp local.settings.sample.json local.settings.json
# Fill in FOUNDRY_PROJECT_ENDPOINT and FOUNDRY_MODEL if you haven't already.
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
az login
func start
```

In another terminal, create the queue and drop a message on it:

```bash
az storage queue create --name support-tickets --connection-string "UseDevelopmentStorage=true"

az storage message put --queue-name support-tickets \
  --connection-string "UseDevelopmentStorage=true" \
  --content "$(cat sample-messages/shipping-refund.json)"
```

Try `return.json` and `ambiguous.json` too. Then peek at the results:

```bash
az storage message peek --queue-name ticket-updates \
  --connection-string "UseDevelopmentStorage=true" --num-messages 10
```

## Make it yours

- Tweak the instructions in `squish.agent.md`. Most of the "tuning" is right there, in plain language.
- Point `SQUISH_MCP_URL` at your own MCP server. The LLM picks tools by their descriptions, so good descriptions matter more than clever names.
- Try [the weather skill](weather.md) on the same host.
