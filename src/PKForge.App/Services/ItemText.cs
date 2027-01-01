using Microsoft.Maui.Networking;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace PKForge.App.Services;

/// <summary>
/// What an item does, in the games' own words: the latest English bag text PokeAPI holds for it
/// ("Master Ball" → item/master-ball). Fetched once and kept beside the item's art; a miss is
/// retried after a day, like the art.
/// </summary>
public static partial class ItemText
{
    private static readonly HttpClient Http = new() { Timeout = TimeSpan.FromSeconds(10) };
    private static readonly SemaphoreSlim Gate = new(3);
    private static readonly TimeSpan MissTtl = TimeSpan.FromHours(20);
    private static long _retryAfter;

    /// <summary>The item's text, or null (unknown item, or offline the first time).</summary>
    public static async Task<string?> GetAsync(string itemName)
    {
        if (string.IsNullOrWhiteSpace(itemName)) return null;
        var directory = Path.Combine(FileSystem.AppDataDirectory, "items");
        var cache = Path.Combine(directory, ItemArt.Slug(itemName) + ".txt");
        var miss = cache + ".miss";
        if (File.Exists(cache))
        {
            try { return await File.ReadAllTextAsync(cache).ConfigureAwait(false); }
            catch (Exception error) when (error is IOException or UnauthorizedAccessException) { return null; }
        }
        if (IsFreshMiss(miss) || Environment.TickCount64 < Interlocked.Read(ref _retryAfter)) return null;
        if (!HasInternet())
        {
            DeferRetry();
            return null;
        }

        await Gate.WaitAsync().ConfigureAwait(false);
        try
        {
            if (File.Exists(cache))
            {
                try { return await File.ReadAllTextAsync(cache).ConfigureAwait(false); }
                catch (Exception error) when (error is IOException or UnauthorizedAccessException) { return null; }
            }
            if (IsFreshMiss(miss)) return null;
            if (!HasInternet())
            {
                DeferRetry();
                return null;
            }

            try
            {
                Directory.CreateDirectory(directory);
                await using var stream = await Http.GetStreamAsync($"https://pokeapi.co/api/v2/item/{ItemArt.Slug(itemName)}/").ConfigureAwait(false);
                using var json = await JsonDocument.ParseAsync(stream).ConfigureAwait(false);
                var text = Latest(json.RootElement);
                if (text is null)
                {
                    await WriteMissAsync(miss).ConfigureAwait(false);
                    return null;
                }
                await File.WriteAllTextAsync(cache, text).ConfigureAwait(false);
                return text;
            }
            catch (HttpRequestException error) when (error.StatusCode == System.Net.HttpStatusCode.NotFound)
            {
                await WriteMissAsync(miss).ConfigureAwait(false);
                return null;
            }
            catch (Exception error) when (error is HttpRequestException or TaskCanceledException or JsonException or IOException or UnauthorizedAccessException)
            {
                // A timeout, offline connection, or temporary API error must not hide this item for a day.
                DeferRetry();
                return null;
            }
        }
        finally
        {
            Gate.Release();
        }
    }

    private static bool HasInternet()
    {
        try { return Connectivity.Current.NetworkAccess is NetworkAccess.Internet or NetworkAccess.ConstrainedInternet; }
        catch { return false; }
    }

    private static void DeferRetry() =>
        Interlocked.Exchange(ref _retryAfter, Environment.TickCount64 + 60_000);

    private static async Task WriteMissAsync(string path)
    {
        try { await File.WriteAllTextAsync(path, "not-found").ConfigureAwait(false); }
        catch (IOException) { }
        catch (UnauthorizedAccessException) { }
    }

    private static bool IsFreshMiss(string path)
    {
        try
        {
            if (!File.Exists(path)) return false;
            if (File.ReadAllText(path) != "not-found")
            {
                File.Delete(path); // Older versions marked transient offline failures as permanent misses.
                return false;
            }
            if (DateTime.UtcNow - File.GetLastWriteTimeUtc(path) < MissTtl) return true;
            File.Delete(path);
        }
        catch (IOException) { }
        catch (UnauthorizedAccessException) { }
        return false;
    }

    /// <summary>The last English bag text, on one line; else the short effect.</summary>
    private static string? Latest(JsonElement item)
    {
        string? found = null;
        if (item.TryGetProperty("flavor_text_entries", out var entries))
            foreach (var entry in entries.EnumerateArray())
                if (entry.GetProperty("language").GetProperty("name").GetString() == "en")
                    found = entry.GetProperty("text").GetString();
        if (found is null && item.TryGetProperty("effect_entries", out var effects))
            foreach (var entry in effects.EnumerateArray())
                if (entry.GetProperty("language").GetProperty("name").GetString() == "en")
                    found = entry.GetProperty("short_effect").GetString();
        return found is null ? null : Spaces().Replace(found.Replace("­\n", "").Replace("-\n", "-"), " ").Trim();
    }

    [GeneratedRegex(@"\s+")]
    private static partial Regex Spaces();
}
