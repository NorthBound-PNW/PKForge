using PKForge.App.Services;
using SkiaSharp;

namespace PKForge.App.Views;

/// <summary>
/// The pictures of what an evolution takes: the ones the app carries, then the player's item pictures.
/// Loaded once; an item none of them has is told by its icon.
/// </summary>
internal static class EvolutionPictures
{
    private static readonly Dictionary<int, (SKImage Image, SKRectI Drawn)?> Made = [];
    private static readonly Dictionary<int, List<Action>> Loading = [];
    private static readonly HashSet<int> Missing = [];
    private static int _generation;

    static EvolutionPictures() => ArtMemory.OnTrim(Made, TrimMemory);

    private static void TrimMemory()
    {
        Action[] waiters;
        lock (Loading)
        {
            _generation++;
            Made.Clear();
            waiters = [.. Loading.Values.SelectMany(values => values).Distinct()];
            Loading.Clear();
        }
        foreach (var waiter in waiters) MainThread.BeginInvokeOnMainThread(waiter);
    }

    /// <summary>Nothing has a picture of it.</summary>
    public static bool None(int item, string name)
    {
        lock (Loading) return item <= 0 || Missing.Contains(item) && ChipItems.Of(name, static () => { }) is null;
    }

    /// <param name="item">PKHeX's modern id; 0 for an item only a hack has.</param>
    public static (SKImage Image, SKRectI Drawn)? Of(int item, string name, Action ready)
    {
        if (item <= 0) return null;
        int generation;
        lock (Loading)
        {
            if (Made.TryGetValue(item, out var known)) return known;
            if (Missing.Contains(item)) return ChipItems.Of(name, ready);
            if (Loading.TryGetValue(item, out var waiters))
            {
                if (!waiters.Contains(ready)) waiters.Add(ready);
                return null;
            }
            Loading[item] = [ready];
            generation = _generation;
        }
        _ = Task.Run(async () =>
        {
            (SKImage Image, SKRectI Drawn)? made = null;
            try
            {
                made = await ReadAsync($"evolution/bitem_{item}.png").ConfigureAwait(false)
                    ?? await ReadAsync($"evolution/aitem_{item}.png").ConfigureAwait(false);
            }
            catch (Exception error) when (error is not OutOfMemoryException)
            {
                AppLog.Warn("evolution-art", $"Could not load evolution item {item}: {error.Message}");
            }

            List<Action>? notify = null;
            var accepted = false;
            lock (Loading)
            {
                if (generation == _generation)
                {
                    if (made is null) Missing.Add(item); else Made[item] = made;
                    Loading.Remove(item, out notify);
                    accepted = true;
                }
            }
            if (!accepted) made?.Image.Dispose();
            else if (notify is { Count: > 0 })
                MainThread.BeginInvokeOnMainThread(() => { foreach (var callback in notify) callback(); });
        });
        return null;
    }

    private static async Task<(SKImage, SKRectI)?> ReadAsync(string path)
    {
        try
        {
            await using var stream = await FileSystem.OpenAppPackageFileAsync(path).ConfigureAwait(false);
            using var bitmap = AppBitmapDecoder.Decode(stream);
            return bitmap is null ? null : (SKImage.FromBitmap(bitmap), ChipArt.Bounds(bitmap));
        }
        catch (Exception error) when (error is not OutOfMemoryException)
        {
            AppLog.Warn("evolution-art", $"Could not read {path}: {error.Message}");
            return null;
        }
    }
}
