using System.Globalization;
using System.Text;
using System.Xml.Linq;

namespace PriceParser.Parsing;

public record ParsedRate(string Code, string Name, int Nominal, decimal Value, decimal UnitRate);

public record ParsedRates(DateOnly Date, IReadOnlyList<ParsedRate> Rates);

public class CbrParseException(string message, Exception? inner = null) : Exception(message, inner);

public static class CbrRatesParser
{
    private static readonly CultureInfo RuCulture = CultureInfo.GetCultureInfo("ru-RU");

    static CbrRatesParser()
    {
        Encoding.RegisterProvider(CodePagesEncodingProvider.Instance);
    }

    public static ParsedRates Parse(Stream xml)
    {
        XDocument document;
        try
        {
            document = XDocument.Load(xml);
        }
        catch (Exception ex)
        {
            throw new CbrParseException("Ответ ЦБ не является корректным XML.", ex);
        }

        var root = document.Root;
        if (root is null || root.Name.LocalName != "ValCurs")
            throw new CbrParseException("В ответе ЦБ нет элемента ValCurs.");

        var dateText = (string?)root.Attribute("Date");
        if (!DateOnly.TryParseExact(dateText, "dd.MM.yyyy", CultureInfo.InvariantCulture, DateTimeStyles.None, out var date))
            throw new CbrParseException($"Некорректная дата в ответе ЦБ: '{dateText}'.");

        var rates = root.Elements("Valute").Select(ParseValute).ToList();
        return new ParsedRates(date, rates);
    }

    private static ParsedRate ParseValute(XElement valute)
    {
        var code = Required(valute, "CharCode").ToUpperInvariant();
        var name = Required(valute, "Name");
        var nominalText = Required(valute, "Nominal");
        if (!int.TryParse(nominalText, NumberStyles.Integer, CultureInfo.InvariantCulture, out var nominal) || nominal <= 0)
            throw new CbrParseException($"Некорректный номинал {code}: '{nominalText}'.");
        var value = ParseDecimal(Required(valute, "Value"), code);

        var unitText = (string?)valute.Element("VunitRate");
        var unitRate = unitText is null
            ? Math.Round(value / nominal, 6)
            : ParseDecimal(unitText.Trim(), code);

        return new ParsedRate(code, name, nominal, value, unitRate);
    }

    private static string Required(XElement valute, string element)
    {
        var text = ((string?)valute.Element(element))?.Trim();
        if (string.IsNullOrEmpty(text))
            throw new CbrParseException($"У валюты {(string?)valute.Attribute("ID")} нет поля {element}.");
        return text;
    }

    private static decimal ParseDecimal(string text, string code)
    {
        if (decimal.TryParse(text, NumberStyles.Number | NumberStyles.AllowExponent, RuCulture, out var result))
            return result;
        throw new CbrParseException($"Некорректное значение курса {code}: '{text}'.");
    }
}
