using Microsoft.EntityFrameworkCore;
using PriceParser.Data;
using PriceParser.Parsing;
using PriceParser.Services;

namespace PriceParser.Endpoints;

public record RateDto(string Code, string Name, int Nominal, decimal Value, decimal UnitRate, DateOnly Date, DateTime FetchedAtUtc)
{
    public static RateDto From(CurrencyRate r) =>
        new(r.Code, r.Name, r.Nominal, r.Value, r.UnitRate, r.Date, DateTime.SpecifyKind(r.FetchedAtUtc, DateTimeKind.Utc));
}

public static class RatesEndpoints
{
    private const int MaxHistoryDays = 366;

    public static IEndpointRouteBuilder MapRatesEndpoints(this IEndpointRouteBuilder app)
    {
        var group = app.MapGroup("/api/rates");

        group.MapGet("/", GetLatestAll);
        group.MapGet("/{code}", GetLatest);
        group.MapGet("/{code}/history", GetHistory);
        group.MapPost("/refresh", Refresh);

        return app;
    }

    private static async Task<IResult> GetLatestAll(AppDbContext db, CancellationToken ct)
    {
        var latestDate = await db.Rates.MaxAsync(r => (DateOnly?)r.Date, ct);
        if (latestDate is null)
            return Results.Ok(Array.Empty<RateDto>());

        var rates = await db.Rates.AsNoTracking()
            .Where(r => r.Date == latestDate)
            .OrderBy(r => r.Code)
            .ToListAsync(ct);
        return Results.Ok(rates.Select(RateDto.From));
    }

    private static async Task<IResult> GetLatest(string code, AppDbContext db, CancellationToken ct)
    {
        if (!IsValidCode(code))
            return InvalidCode(code);

        var normalized = code.ToUpperInvariant();
        var rate = await db.Rates.AsNoTracking()
            .Where(r => r.Code == normalized)
            .OrderByDescending(r => r.Date)
            .FirstOrDefaultAsync(ct);

        return rate is null
            ? Results.Problem(statusCode: StatusCodes.Status404NotFound, title: $"Курс валюты {normalized} не найден")
            : Results.Ok(RateDto.From(rate));
    }

    private static async Task<IResult> GetHistory(string code, DateOnly? from, DateOnly? to, AppDbContext db, TimeProvider time, CancellationToken ct)
    {
        if (!IsValidCode(code))
            return InvalidCode(code);

        var end = to ?? DateOnly.FromDateTime(time.GetUtcNow().UtcDateTime);
        var start = from ?? end.AddDays(-30);

        if (start > end)
            return Results.Problem(statusCode: StatusCodes.Status400BadRequest, title: "Параметр from не может быть позже to");
        if (end.DayNumber - start.DayNumber > MaxHistoryDays)
            return Results.Problem(statusCode: StatusCodes.Status400BadRequest, title: $"Период не может превышать {MaxHistoryDays} дней");

        var normalized = code.ToUpperInvariant();
        var rates = await db.Rates.AsNoTracking()
            .Where(r => r.Code == normalized && r.Date >= start && r.Date <= end)
            .OrderBy(r => r.Date)
            .ToListAsync(ct);
        return Results.Ok(rates.Select(RateDto.From));
    }

    private static async Task<IResult> Refresh(DateOnly? date, RatesUpdater updater, ILogger<RatesUpdater> logger, CancellationToken ct)
    {
        try
        {
            var result = await updater.UpdateAsync(date, ct);
            return Results.Ok(result);
        }
        catch (Exception ex) when (ex is HttpRequestException or CbrParseException || ex is TaskCanceledException && !ct.IsCancellationRequested)
        {
            logger.LogWarning(ex, "Источник курсов недоступен или вернул некорректные данные");
            return Results.Problem(statusCode: StatusCodes.Status502BadGateway, title: "Не удалось получить курсы от ЦБ РФ");
        }
    }

    private static bool IsValidCode(string code) =>
        code.Length == 3 && code.All(char.IsAsciiLetter);

    private static IResult InvalidCode(string code) =>
        Results.Problem(statusCode: StatusCodes.Status400BadRequest, title: $"Некорректный код валюты: '{code}'");
}
