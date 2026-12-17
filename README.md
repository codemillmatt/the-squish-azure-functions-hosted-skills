# Azure Functions Hosted Skills, Meet The Squish

Here from the blog? You really should go read it - it's good! 

Anyway, there are 2 Hosted Skills Functions in this sample. 

1. We'll ask **Weather** for an excuse to take the day off.
2. Then we'll demo the real power of Azure Functions Hosted skills: we'll send **The Squish** function two almost identical support tickets and watch it pick different tools. The power here is that we're letting it pick the appropriate deterministic tooling based on our caller's intent.

Both skills run in the same local Function App.

Here's how to set things up:

## 1. Install the Azure Functions Hosted Skills canvas

1. In the GitHub Copilot desktop app, open **Customize → Plugins**.
2. Search for **Azure Functions Hosted Skills** and select **Install**. If it isn't listed, use the marketplace gear to add `microsoft/azure-dev-tools`, then search again.
3. Quit Copilot completely and reopen it. We'll open the canvas after the app is ready.

## 2. Get the sample and connect to Foundry

In Bash or zsh on macOS or Linux, run:

```bash
git clone https://github.com/codemillmatt/the-squish-azure-functions-hosted-skills.git
cd the-squish-azure-functions-hosted-skills
./setup.sh
```

Setup checks your tools, prompts you to sign in to Azure if needed, and prepares the Python environment and settings file. If you're missing a tool, follow the install link it prints and run `./setup.sh` again. [See exactly what setup does](docs/setup.md).

Check the subscription printed by setup. If your Foundry project is in a different one, run `az account set --subscription "<subscription name or ID>"`. Need a project or model? Follow the [Microsoft Foundry quickstart](https://learn.microsoft.com/azure/foundry/tutorials/quickstart-create-foundry-resources).

Open `squish/local.settings.json`. Under `Values`, replace two placeholders:

| Setting | What to paste |
|---|---|
| `FOUNDRY_PROJECT_ENDPOINT` | The full project URL, including `/api/projects/<project>` |
| `FOUNDRY_MODEL` | The deployment name you chose in Foundry, which can differ from the model name |

Leave `AZURE_FUNCTIONS_AGENTS_PROVIDER` set to `foundry`. If you already had a settings file, [compare it with the sample](squish/local.settings.sample.json). Setup won't overwrite it.

## 3. Start the store, then open Squish

1. From the repo root, run `dotnet run --project squish-mcp-dotnet`. Wait for `Now listening on: http://localhost:7073` and leave that terminal open. The store uses a separate port from the Functions host. **Only trying Weather?** Skip this step.
2. Open the cloned repo in Copilot app. In a new chat, ask: **Open the Azure Functions Hosted Skills canvas**.
3. Select **Local Function App → Open existing app…** (or **Switch existing app…**). Enter `squish` and select **Open app**. If Copilot is using a different checkout, enter the full path to the `squish` folder you just set up.

   <img src="docs/images/open-squish.png" width="512" alt="Open existing Hosted Skills app dialog with squish in the folder field and the Open app button below it.">

4. Check **Model Endpoint → Existing** for your Foundry deployment. The dropdowns are read-only for an existing app. Copilot hosts the canvas, but this version doesn't offer GitHub Copilot as the model provider for an existing app. To change Foundry models, edit `squish/local.settings.json` and restart the host.
5. Select **Start local function** if it hasn't started automatically. Wait for the host to show **Running**. The canvas starts or reuses [Azurite](https://learn.microsoft.com/azure/storage/common/storage-use-azurite) for the local queues.

## 4. Try Weather over HTTP

1. Under **Trigger**, select **HTTP**. Next to **Skill instructions**, look for **Take The Day Off Weather**.
2. Expand **Parameters**. Leave the headers as `{}` and use the sample in **Parameters JSON object**. Yes, the typo is intentional.

   ```json
   { "message": "Whoa, what's the weather in seatle 2day?" }
   ```

   <img src="docs/images/weather-http.png" width="610" alt="HTTP selected with the weather question in Parameters JSON object, not Request headers JSON. The skill picker shows weather.agent.md.">

3. Select **Invoke Trigger**. Look for a `200` in **Trigger activity** and a reply with Seattle's weather and a reason to take the day off.

## 5. Send The Squish a support ticket

> [!WARNING]
> **Invoke Trigger won't run the Squish function. Send all three tickets from the terminal.**
>
> **Invoke Trigger** worked for Weather, but in **Queue** mode the canvas sends messages to its own queue. [The Squish](squish/squish.agent.md) listens on `support-tickets`, so it won't receive them.

Select **Queue** under **Trigger** to see **The Squish** next to **Skill instructions**. You can skip the **Queue message JSON** box shown below.

<img src="docs/images/squish-queue.png" width="610" alt="Queue selected with a sample shipping refund ticket. The skill picker now shows The Squish and squish.agent.md.">

### What are we asking The Squish to do?

Expand **Skill instructions** and look for these lines from [squish.agent.md](squish/squish.agent.md):

> Read the whole message. Work out what the customer wants help with,
> not just what went wrong with the order.

That distinction matters. The first two customers both got a late delivery. Does that mean they both want a shipping refund?

The skill tells the model to pick a tool based on what the customer wants, let the store's code decide what's allowed, and save the reply on the ticket. If the request could mean two different things, the instruction is simple: **“Don't guess.”** Hand it to a human.

The instructions stay the same for all three tickets. Each command sends a `ticket_id` and the customer's exact words in `customer_message`.

### Ticket 1: [Shipping refund](squish/sample-messages/shipping-refund.json) (`TCK-1001`)

> Everything in the order is fine. But it wasn't delivered until Monday and I paid extra to get it on Friday. **Can I get that back?**

Here, “that” refers to the extra money the customer paid for shipping. Open a **second terminal at the repo root** and send the ticket to `support-tickets`:

```bash
az storage queue create --name support-tickets --connection-string "UseDevelopmentStorage=true"
ticket=$(cat squish/sample-messages/shipping-refund.json) &&
az storage message put --queue-name support-tickets \
  --connection-string "UseDevelopmentStorage=true" \
  --content "$ticket"
```

Switch back to the **terminal log in the canvas**. Look for two lines like these. Your timestamps will be different.

```text
[2026-12-17T20:06:46.453Z] Function name: process_shipping_refund
[2026-12-17T20:06:46.458Z] Function process_shipping_refund succeeded.
```

Next, look for `Function update_ticket_info succeeded.` That means the store saved the reply. Back in your terminal, read it without removing it from the queue:

```bash
az storage message peek --queue-name ticket-updates \
  --connection-string "UseDevelopmentStorage=true" --num-messages 10 \
  --query "[].content" -o tsv
```

### Ticket 2: [Return](squish/sample-messages/return.json) (`TCK-1002`)

> Everything in the order is fine. But it wasn't delivered until Monday and I paid extra to get it on Friday. **Can I send them back?**

Only the last question changed. Now “them” refers to the items. Send the second ticket from the same terminal:

```bash
ticket=$(cat squish/sample-messages/return.json) &&
az storage message put --queue-name support-tickets \
  --connection-string "UseDevelopmentStorage=true" \
  --content "$ticket"
```

In the canvas log, look for a return instead of a shipping refund:

```text
[2026-12-17T20:07:12.104Z] Function name: process_return
[2026-12-17T20:07:12.110Z] Function process_return succeeded.
```

### Ticket 3: [Ambiguous request](squish/sample-messages/ambiguous.json) (`TCK-1003`)

> The blue one showed up late and it's not really what I expected. **Can you fix this?**

Would a shipping refund fix it? A return? An exchange? The customer hasn't said. Send the ticket to see what The Squish does:

```bash
ticket=$(cat squish/sample-messages/ambiguous.json) &&
az storage message put --queue-name support-tickets \
  --connection-string "UseDevelopmentStorage=true" \
  --content "$ticket"
```

This time, the canvas log should show that The Squish handed the ticket to a human instead of guessing:

```text
[2026-12-17T20:07:38.221Z] Function name: escalate_ticket
[2026-12-17T20:07:38.229Z] Function escalate_ticket succeeded.
```

When you're done, select **Stop local function** and press **Ctrl+C** in the store terminal.

## If you get stuck

- **The host won't start:** Run **Doctor** in the canvas. Check that you opened the folder containing `host.json`, `local.settings.json`, and `.venv`.
- **Weather works, but no ticket reaches the store:** Check that `SQUISH_MCP_URL` in `squish/local.settings.json` points to `http://localhost:7073/mcp` for the default store launch profile. Restart the Functions host after editing the setting.
- **Foundry is green, but you get “The saved Azure target subscription is unavailable” or “Load failed”:** The canvas saves a separate Azure Function App target. Signing in again may not clear it. Avoid **Refresh** on the Azure Function App tab while that subscription error is showing; it can crash the plugin. To keep going, [run without the canvas](squish/README.md#by-hand).

<details>
<summary>Reset a stale canvas subscription on macOS</summary>

First confirm the correct subscription with `az account show`. Quit Copilot completely. Under `~/.azure-functions-hosted-skills/azure-functions-hosted-skills/`, find the folder whose `source-mode.json` points to your `squish` folder. If you can't identify it, don't change anything.

Back up that folder's `subscription-scopes.json`. In the original file, set the `model` and `azure` entries to `null`, leaving any other entries alone. Reopen Copilot and the canvas so it can pick up your current Azure CLI subscription. This resets both saved choices for that canvas, not your Foundry project.

</details>

## How the store demo works

The [skill instructions](squish/squish.agent.md) tell the model how to interpret a ticket. The [MCP tools](squish-mcp-dotnet/StoreTools.cs) and the [REST API](squish-mcp-dotnet/Program.cs) call the same [store service](squish-mcp-dotnet/StoreService.cs). The sample logs store actions instead of issuing real refunds, but it really does write the reply to `ticket-updates`.

```mermaid
flowchart LR
    C[Customer message] --> Q1[(support-tickets)]
    Q1 --> S[squish.agent.md]
    S <-->|instructions + message| LLM[Foundry model]
    S --> M[MCP tools]
    C2[Existing HTTP clients] --> API[.NET minimal API]
    M --> B[Store service]
    API --> B
    B -->|update_ticket_info| Q2[(ticket-updates)]
```

For more detail, see the [Weather walkthrough](squish/weather.md), [Function App](squish/README.md), and [store API and MCP tools](squish-mcp-dotnet/README.md).
