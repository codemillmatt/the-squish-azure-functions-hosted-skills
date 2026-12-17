# The party trick: take the day off weather

This is the "whoa, it can do that?" demo from the blog. You send a message like *"Whoa, what's the weather in seatle 2day?"* and get back something like *"It's 62 F and sunny in Seattle. If you don't take today off from work you'll never see the sun again."*

There's no weather code to write. This skill runs in the same Function App as the support-ticket skill.

## What's going on

| File | What it does |
|---|---|
| `weather.agent.md` | The whole "function." The frontmatter sets up the `weather` HTTP route, describes its request body, and disables MCP so it can't call the store's tools. The Markdown body says *what* to do. |
| `agents.config.yaml` | Limits `web_request` to the weather APIs. |
| `function_app.py` | Calls `create_function_app()` once to register both skills in the same host. |

When a request comes in:

1. Functions does what it always does. It runs the HTTP trigger and hands over the request body. No digging through the request yourself.
2. The Hosted Skills runtime takes the instructions from `weather.agent.md` plus the request, and gives them to the LLM.
3. The LLM reads "seatle 2day" and works out you mean Seattle, today.
4. It asks the harness to run the built-in `web_request` tool to get the current conditions from the weather API.
5. It turns the forecast into a snarky reason to skip work, and the runtime returns that as the HTTP response.

Could you write this yourself? Totally. That's why it's a party trick. The squish sample is where it gets interesting.

## Run it

Start the shared [Squish Function App](README.md#run-it) if it isn't already running. Weather uses that app's model settings and doesn't call the store's MCP server. Send an HTTP request from the Hosted Skills canvas or run:

```bash
curl -X POST http://localhost:7071/api/weather \
  -H "Content-Type: application/json" \
  -d '{"message": "Whoa, what'"'"'s the weather in seatle 2day?"}'
```

Locally, the function key isn't checked. In Azure, add `?code=<function key>`.
