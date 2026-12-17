# The store's minimal API and MCP wrapper (.NET)

This is the "your existing code" part of the squish sample: a regular .NET 10 minimal web API with a thin MCP wrapper. It is **not** a Function App. Only the Hosted Skill in [`../squish/`](../squish/) runs on Azure Functions.

The demo story: you already have a store API that processes returns, refunds shipping, exchanges items, and updates tickets. But how do you agenticize this code to react to incoming messages that may look really close? Our goal here is to let the model pick out what functionality below to call based on the intent of the user.

## What stays the same, and what gets added

- [`StoreService.cs`](StoreService.cs) is the existing store logic. It knows nothing about MCP or LLMs.
- [`Program.cs`](Program.cs) exposes that service through ordinary HTTP endpoints. Existing clients can keep calling them.
- [`StoreTools.cs`](StoreTools.cs) is the MCP wrapper. Each tool delegates to the same service; there are no duplicate business rules or HTTP calls back into the app.
- [`StoreContracts.cs`](StoreContracts.cs) defines the API requests and results.

Both entry points run in the same ASP.NET Core process:

```mermaid
flowchart LR
    C[Existing HTTP clients] --> A[Minimal API endpoints]
    H[Azure Functions Hosted Skill] --> M[MCP tools at /mcp]
    A --> S[StoreService]
    M --> S
    S --> Q[(ticket-updates queue)]
```

To walk through the demo, show an HTTP call first, then the service, then the thin MCP tools. The Hosted Skill handles "what does this customer mean?" The same store code still handles the action.

## Endpoints and tools

Each REST endpoint is a `POST` under `/api/tickets/{ticketId}`. Request bodies use JSON with snake_case property names.

| REST endpoint | Request body | MCP tool | What it actually does |
|---|---|---|---|
| `/returns` | `items`, optional `reason` | `process_return` | Logs and returns an approved result |
| `/shipping-refunds` | `reason` | `process_shipping_refund` | Logs and returns an approved result |
| `/exchanges` | `items`, `requested_change` | `exchange_items` | Logs and returns an approved result |
| `/escalations` | `reason` | `escalate_ticket` | Logs a warning and returns a result |
| `/updates` | `status`, `reply` | `update_ticket_info` | Writes JSON to the `ticket-updates` Storage queue and returns it |

MCP tools take `ticket_id` as an argument instead of a URL segment. The tool names, argument names, and result fields match the Hosted Skill's instructions.

The first four actions are stubs, just as before. In a real store, this service would contain the final-sale checks, shipping-tier lookups, and refund API calls.

## How the MCP wrapper works

`AddMcpServer().WithHttpTransport(...).WithTools<StoreTools>()` registers the official MCP C# SDK. `MapMcp("/mcp")` exposes its Streamable HTTP endpoint.

`[McpServerTool(Name = "...")]` exposes each wrapper method as a tool. `[Description]` on methods and parameters tells the LLM when to use a tool and what to pass. The descriptions distinguish "send the items back" from "refund the shipping charge."

`update_ticket_info` uses `Azure.Storage.Queues` through the store service, not a Functions output binding. It creates the queue if needed, writes plain JSON (no base64), and returns success only after the send completes. Storage errors fail the HTTP request or MCP tool call.

## Run it

You need the .NET 10 SDK and Azurite running. Azure Functions Core Tools is **not** needed for this project.

```bash
cd squish-mcp-dotnet
dotnet run
```

The launch profile uses `http://localhost:7073` and Development settings. [`appsettings.Development.json`](appsettings.Development.json) points storage at Azurite. The queue client uses Storage API version `2025-11-05` for emulator compatibility; you do not need to disable Azurite's API version checks.

Try the existing API without any LLM or MCP client:

```bash
curl http://localhost:7073/api/tickets/demo-001/shipping-refunds \
  -H "Content-Type: application/json" \
  -d '{"reason":"Paid for Friday delivery, arrived Monday"}'

curl http://localhost:7073/api/tickets/demo-001/updates \
  -H "Content-Type: application/json" \
  -d '{"status":"resolved","reply":"Your expedited shipping charge has been refunded."}'
```

Then connect an HTTP MCP client to `http://localhost:7073/mcp`, or start the squish Hosted Skill with `SQUISH_MCP_URL` set to that URL. It discovers all five tools. If you update an existing local settings file, restart the Functions host to pick up the change.

After an update, peek at the queue:

```bash
az storage message peek --queue-name ticket-updates \
  --connection-string "UseDevelopmentStorage=true" --num-messages 10
```

For another storage account, set `ConnectionStrings__StoreStorage` in the environment or use .NET configuration. Do not commit credentials.

This is an unauthenticated, local demo. There is no Functions system key. Before exposing either the REST API or MCP endpoint remotely, add authentication and authorization and use HTTPS.
