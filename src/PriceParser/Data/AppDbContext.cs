using Microsoft.EntityFrameworkCore;

namespace PriceParser.Data;

public class AppDbContext(DbContextOptions<AppDbContext> options) : DbContext(options)
{
    public DbSet<CurrencyRate> Rates => Set<CurrencyRate>();

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        var rate = modelBuilder.Entity<CurrencyRate>();
        rate.Property(r => r.Code).HasMaxLength(3).IsRequired();
        rate.Property(r => r.Name).HasMaxLength(128).IsRequired();
        rate.HasIndex(r => new { r.Code, r.Date }).IsUnique();
        rate.HasIndex(r => r.Date);
    }
}
