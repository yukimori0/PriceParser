using System.Globalization;

namespace PriceParser.Parsing;

public interface IRatesSource
{
    Task<ParsedRates> GetRatesAsync(DateOnly? date, CancellationToken cancellationToken);
}

public class CbrRatesClient(HttpClient httpClient) : IRatesSource
{
    public async Task<ParsedRates> GetRatesAsync(DateOnly? date, CancellationToken cancellationToken)
    {
        var url = date is null
            ? "scripts/XML_daily.asp"
            : $"scripts/XML_daily.asp?date_req={date.Value.ToString("dd/MM/yyyy", CultureInfo.InvariantCulture)}";

        using var response = await httpClient.GetAsync(url, cancellationToken);
        response.EnsureSuccessStatusCode();

        await using var stream = await response.Content.ReadAsStreamAsync(cancellationToken);
        return CbrRatesParser.Parse(stream);
    }
}
