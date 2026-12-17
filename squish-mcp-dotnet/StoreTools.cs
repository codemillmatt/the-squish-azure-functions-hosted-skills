using System.ComponentModel;
using ModelContextProtocol.Server;

namespace SquishMcp;

[McpServerToolType]
public class StoreTools(StoreService store)
{
    [McpServerTool(Name = "process_return")]
    [Description("Checks whether the customer can send items back for a refund and, if allowed, starts the return. " +
        "Use when the customer wants to send items back.")]
    public StoreActionResult ProcessReturn(
        [Description("The support ticket ID from the queue message.")] string ticket_id,
        [Description("The items the customer wants to return, in their words. Use 'entire order' if they mean everything.")] string items,
        [Description("Why the customer wants to return the items.")] string? reason = null) =>
        store.ProcessReturn(ticket_id, items, reason);

    [McpServerTool(Name = "process_shipping_refund")]
    [Description("Checks whether the customer can get their shipping charge refunded and, if allowed, refunds it. " +
        "Use when the customer is fine with the items but the delivery was late or the paid shipping speed was not met.")]
    public StoreActionResult ProcessShippingRefund(
        [Description("The support ticket ID from the queue message.")] string ticket_id,
        [Description("What went wrong with the shipping, for example 'paid for Friday delivery, arrived Monday'.")] string reason) =>
        store.ProcessShippingRefund(ticket_id, reason);

    [McpServerTool(Name = "exchange_items")]
    [Description("Checks whether the customer can swap items for a different size, color, or replacement and, if allowed, starts the exchange. " +
        "Use when the customer wants a different or replacement item, not their money back.")]
    public StoreActionResult ExchangeItems(
        [Description("The support ticket ID from the queue message.")] string ticket_id,
        [Description("The items the customer wants to exchange.")] string items,
        [Description("What the customer wants instead, for example 'size large' or 'same item, not broken'.")] string requested_change) =>
        store.ExchangeItems(ticket_id, items, requested_change);

    [McpServerTool(Name = "escalate_ticket")]
    [Description("Hands the ticket to a human support agent. Use when the request is unclear, could mean more than one thing, " +
        "a check fails, or no other tool covers the request.")]
    public StoreActionResult EscalateTicket(
        [Description("The support ticket ID from the queue message.")] string ticket_id,
        [Description("Why a human needs to look at this ticket.")] string reason) =>
        store.EscalateTicket(ticket_id, reason);

    [McpServerTool(Name = "update_ticket_info")]
    [Description("Saves the reply to the customer and the outcome on the support ticket. Call this once at the end, after the other tools.")]
    public Task<TicketUpdate> UpdateTicketInfo(
        [Description("The support ticket ID from the queue message.")] string ticket_id,
        [Description("The ticket outcome: resolved, escalated, or needs_info.")] string status,
        [Description("The reply to send to the customer, based on the tool results.")] string reply,
        CancellationToken cancellationToken) =>
        store.UpdateTicketInfoAsync(ticket_id, status, reply, cancellationToken);
}
