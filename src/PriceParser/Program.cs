using Microsoft.EntityFrameworkCore;
using PriceParser.Data;
using PriceParser.Endpoints;
using PriceParser.Parsing;
using PriceParser.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddProblemDetails();
builder.Services.AddSingleton(TimeProvider.System);
builder.Services.AddDbContext<AppDbContext>(options =>
    options.UseSqlite(builder.Configuration.GetConnectionString("Default")));
builder.Services.AddHttpClient<IRatesSource, CbrRatesClient>(client =>
{
    client.BaseAddress = new Uri(builder.Configuration["Cbr:BaseUrl"] ?? "https://www.cbr.ru/");
    client.Timeout = TimeSpan.FromSeconds(20);
    client.DefaultRequestHeaders.UserAgent.ParseAdd("PriceParser/1.0");
});
builder.Services.AddScoped<RatesUpdater>();
builder.Services.Configure<RatesRefreshOptions>(builder.Configuration.GetSection("RatesRefresh"));
builder.Services.AddHostedService<RatesRefreshWorker>();

var app = builder.Build();

using (var scope = app.Services.CreateScope())
{
    scope.ServiceProvider.GetRequiredService<AppDbContext>().Database.EnsureCreated();
}

app.UseExceptionHandler();
app.UseStatusCodePages();

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));
app.MapRatesEndpoints();

app.Run();

public partial class Program;
