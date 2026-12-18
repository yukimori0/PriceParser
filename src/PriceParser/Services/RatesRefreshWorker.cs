namespace PriceParser.Services;

public class RatesRefreshOptions
{
    public bool Enabled { get; set; } = true;
    public TimeSpan Interval { get; set; } = TimeSpan.FromHours(6);
}

public class RatesRefreshWorker(
    IServiceScopeFactory scopeFactory,
    Microsoft.Extensions.Options.IOptions<RatesRefreshOptions> options,
    ILogger<RatesRefreshWorker> logger) : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        if (!options.Value.Enabled)
            return;

        using var timer = new PeriodicTimer(options.Value.Interval);
        do
        {
            await RefreshOnceAsync(stoppingToken);
        }
        while (await timer.WaitForNextTickAsync(stoppingToken));
    }

    private async Task RefreshOnceAsync(CancellationToken stoppingToken)
    {
        try
        {
            using var scope = scopeFactory.CreateScope();
            var updater = scope.ServiceProvider.GetRequiredService<RatesUpdater>();
            var result = await updater.UpdateAsync(null, stoppingToken);
            logger.LogInformation("Курсы на {Date} обновлены: добавлено {Added}, обновлено {Updated}",
                result.Date, result.Added, result.Updated);
        }
        catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
        {
        }
        catch (Exception ex)
        {
            logger.LogError(ex, "Не удалось обновить курсы валют");
        }
    }
}
