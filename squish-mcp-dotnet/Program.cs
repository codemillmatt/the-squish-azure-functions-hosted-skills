using System.Text.Json;
using Azure.Storage.Queues;
using ModelContextProtocol.AspNetCore;
using ModelContextProtocol.Protocol;
using SquishMcp;

var builder = WebApplication.CreateBuilder(args);

builder.Services.ConfigureHttpJsonOptions(options =>
{
    options.SerializerOptions.PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower;
    options.SerializerOptions.RespectRequiredConstructorParameters = true;
    options.SerializerOptions.RespectNullableAnnotations = true;
});
builder.Services.AddSingleton(_ => new QueueClient(
    builder.Configuration.GetConnectionString("StoreStorage")
        ?? throw new InvalidOperationException("Set ConnectionStrings:StoreStorage to the store's Storage connection string."),
    StoreService.TicketUpdatesQueue,
    // Keep the wire API compatible with Azurite as well as Azure Storage.
    new QueueClientOptions(QueueClientOptions.ServiceVersion.V2025_11_05)
    {
        MessageEncoding = QueueMessageEncoding.None
    }));
builder.Services.AddSingleton<StoreService>();
builder.Services.AddMcpServer(options =>
{
    options.ServerInfo = new Implementation { Name = "squish-store", Version = "1.0.0" };
    options.ServerInstructions =
        "Customer service tools for an online store with unreliable shipping. " +
        "Check what the store can do for a ticket, then record the outcome with update_ticket_info.";
})
    .WithHttpTransport(options => options.SessionMode = HttpServerSessionMode.Stateless)
    .WithTools<StoreTools>();

var app = builder.Build();

var tickets = app.MapGroup("/api/tickets/{ticketId}");
tickets.MapPost("/returns", (string ticketId, ReturnRequest request, StoreService store) =>
    store.ProcessReturn(ticketId, request.Items, request.Reason));
tickets.MapPost("/shipping-refunds", (string ticketId, ReasonRequest request, StoreService store) =>
    store.ProcessShippingRefund(ticketId, request.Reason));
tickets.MapPost("/exchanges", (string ticketId, ExchangeRequest request, StoreService store) =>
    store.ExchangeItems(ticketId, request.Items, request.RequestedChange));
tickets.MapPost("/escalations", (string ticketId, ReasonRequest request, StoreService store) =>
    store.EscalateTicket(ticketId, request.Reason));
tickets.MapPost("/updates", (string ticketId, TicketUpdateRequest request, StoreService store, CancellationToken cancellationToken) =>
    store.UpdateTicketInfoAsync(ticketId, request.Status, request.Reply, cancellationToken));

app.MapMcp("/mcp");

app.Run();
