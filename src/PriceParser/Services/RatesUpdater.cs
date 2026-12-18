using Microsoft.EntityFrameworkCore;
using PriceParser.Data;
using PriceParser.Parsing;

namespace PriceParser.Services;

public record UpdateResult(DateOnly Date, int Added, int Updated);

public class RatesUpdater(AppDbContext db, IRatesSource source, TimeProvider time)
{
    public async Task<UpdateResult> UpdateAsync(DateOnly? date, CancellationToken cancellationToken)
    {
        var parsed = await source.GetRatesAsync(date, cancellationToken);
        var fetchedAt = time.GetUtcNow().UtcDateTime;

        var existing = await db.Rates
            .Where(r => r.Date == parsed.Date)
            .ToDictionaryAsync(r => r.Code, cancellationToken);

        int added = 0, updated = 0;
        foreach (var rate in parsed.Rates.DistinctBy(r => r.Code))
        {
            if (existing.TryGetValue(rate.Code, out var entity))
            {
                entity.Name = rate.Name;
                entity.Nominal = rate.Nominal;
                entity.Value = rate.Value;
                entity.UnitRate = rate.UnitRate;
                entity.FetchedAtUtc = fetchedAt;
                updated++;
            }
            else
            {
                db.Rates.Add(new CurrencyRate
                {
                    Code = rate.Code,
                    Name = rate.Name,
                    Nominal = rate.Nominal,
                    Value = rate.Value,
                    UnitRate = rate.UnitRate,
                    Date = parsed.Date,
                    FetchedAtUtc = fetchedAt
                });
                added++;
            }
        }

        await db.SaveChangesAsync(cancellationToken);
        return new UpdateResult(parsed.Date, added, updated);
    }
}
