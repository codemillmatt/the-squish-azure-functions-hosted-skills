using System.Text.Json;
using Azure.Storage.Queues;

namespace SquishMcp;

public class StoreService(QueueClient ticketUpdates, ILogger<StoreService> logger)
{
    public const string TicketUpdatesQueue = "ticket-updates";

    public StoreActionResult ProcessReturn(string ticketId, string items, string? reason)
    {
        logger.LogInformation("[process_return] ticket={TicketId} items={Items} reason={Reason}", ticketId, items, reason);

        return new(ticketId, "process_return", Approved: true,
            $"Return approved for: {items}. A prepaid return label was emailed to the customer. Refund issued when the items arrive.");
    }

    public StoreActionResult ProcessShippingRefund(string ticketId, string reason)
    {
        logger.LogInformation("[process_shipping_refund] ticket={TicketId} reason={Reason}", ticketId, reason);

        return new(ticketId, "process_shipping_refund", Approved: true,
            "Expedited shipping charge refunded to the original payment method. It shows up in 3-5 business days.");
    }

    public StoreActionResult ExchangeItems(string ticketId, string items, string requestedChange)
    {
        logger.LogInformation("[exchange_items] ticket={TicketId} items={Items} change={Change}", ticketId, items, requestedChange);

        return new(ticketId, "exchange_items", Approved: true,
            $"Exchange approved: {items} -> {requestedChange}. The replacement ships when the return is scanned.");
    }

    public StoreActionResult EscalateTicket(string ticketId, string reason)
    {
        logger.LogWarning("[escalate_ticket] ticket={TicketId} reason={Reason}", ticketId, reason);

        return new(ticketId, "escalate_ticket", Approved: true,
            "Ticket escalated to the human support queue. A person will follow up within one business day.");
    }

    public async Task<TicketUpdate> UpdateTicketInfoAsync(
        string ticketId, string status, string reply, CancellationToken cancellationToken)
    {
        var update = new TicketUpdate(ticketId, status, reply, DateTimeOffset.UtcNow);
        var message = JsonSerializer.Serialize(update);

        await ticketUpdates.CreateIfNotExistsAsync(cancellationToken: cancellationToken);
        await ticketUpdates.SendMessageAsync(message, cancellationToken);
        logger.LogInformation("[update_ticket_info] wrote to '{Queue}': {Update}", TicketUpdatesQueue, message);

        return update;
    }
}
