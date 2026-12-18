namespace PriceParser.Data;

public class CurrencyRate
{
    public int Id { get; set; }
    public required string Code { get; set; }
    public required string Name { get; set; }
    public int Nominal { get; set; }
    public decimal Value { get; set; }
    public decimal UnitRate { get; set; }
    public DateOnly Date { get; set; }
    public DateTime FetchedAtUtc { get; set; }
}
