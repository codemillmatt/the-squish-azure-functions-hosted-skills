using System.Text.Json.Serialization;

namespace SquishMcp;

public record ReturnRequest(string Items, string? Reason = null);
public record ReasonRequest(string Reason);
public record ExchangeRequest(string Items, string RequestedChange);
public record TicketUpdateRequest(string Status, string Reply);

public record StoreActionResult(
    [property: JsonPropertyName("ticket_id")] string TicketId,
    [property: JsonPropertyName("tool")] string Tool,
    [property: JsonPropertyName("approved")] bool Approved,
    [property: JsonPropertyName("detail")] string Detail);

public record TicketUpdate(
    [property: JsonPropertyName("ticket_id")] string TicketId,
    [property: JsonPropertyName("status")] string Status,
    [property: JsonPropertyName("reply")] string Reply,
    [property: JsonPropertyName("updated_at")] DateTimeOffset UpdatedAt);
