using Microsoft.Maui.Networking;
using PKForge.Domain;

namespace PKForge.App.Services;

/// <summary>
/// An item's lore (description, first game, wild holders) from PokéAPI, keyed like
/// <see cref="ItemArt"/> by the item's English name. Fetched once and kept on disk, so the
/// bag reads it offline afterwards; a miss is retried after a day.
/// </summary>
public static class ItemLoreSource
{
    private static readonly HttpClient Http = new() { Timeout = TimeSpan.FromSeconds(10) };
    private static readonly SemaphoreSlim Gate = new(3);
    private static readonly TimeSpan MissTtl = TimeSpan.FromHours(20);
    private static long _retryAfter;

    /// <summary>The item's lore, or null (unknown to PokéAPI, or offline the first time).</summary>
    public static async Task<ItemLore?> GetAsync(string itemName)
    {
        if (string.IsNullOrWhiteSpace(itemName)) return null;
        var slug = ItemArt.Slug(itemName);
        var directory = Path.Combine(FileSystem.AppDataDirectory, "items", "lore");
        var cache = Path.Combine(directory, slug + ".json");
        var miss = cache + ".miss";
        if (File.Exists(cache))
        {
            try { return ItemLores.Parse(await File.ReadAllTextAsync(cache).ConfigureAwait(false)); }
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
                try { return ItemLores.Parse(await File.ReadAllTextAsync(cache).ConfigureAwait(false)); }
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
                var json = await Http.GetStringAsync($"https://pokeapi.co/api/v2/item/{slug}").ConfigureAwait(false);
                var lore = ItemLores.Parse(json);
                if (lore is null)
                {
                    await WriteMissAsync(miss).ConfigureAwait(false);
                    return null;
                }
                await File.WriteAllTextAsync(cache, json).ConfigureAwait(false);
                return lore;
            }
            catch (HttpRequestException error) when (error.StatusCode == System.Net.HttpStatusCode.NotFound)
            {
                await WriteMissAsync(miss).ConfigureAwait(false);
                return null;
            }
            catch (Exception error) when (error is HttpRequestException or TaskCanceledException or IOException or UnauthorizedAccessException or InvalidDataException)
            {
                // A transient network/cache failure is not a permanent "unknown item" result.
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
}
