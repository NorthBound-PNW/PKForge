using SkiaSharp;

namespace PKForge.App.Services;

/// <summary>
/// Bounded cache of Home's game-cover images. The same save can be visible in both shelf layouts,
/// so lookups and worker completion share one gate. A trim rejects workers that began against the
/// previous generation; images come from GameIcons' shared cache, so this layer only drops references.
/// </summary>
internal static class HomeStageCoverCache
{
    private const int Capacity = 48;
    private static readonly object Gate = new();
    private static readonly Dictionary<string, (SKImage? Image, bool Known)> Covers = new(StringComparer.Ordinal);
    private static readonly Queue<string> Eviction = new();
    private static readonly HashSet<string> Loading = new(StringComparer.Ordinal);
    private static readonly Dictionary<string, List<Action>> Waiters = new(StringComparer.Ordinal);
    private static int _generation;

    static HomeStageCoverCache() => ArtMemory.OnTrim(Covers, Trim);

    private static void Trim()
    {
        lock (Gate)
        {
            _generation++;
            Covers.Clear();
            Eviction.Clear();
        }
    }

    public static SKImage? Get(string key, Func<Task<SKImage?>> load, Action? loaded, out bool known)
    {
        int generation;
        lock (Gate)
        {
            if (Covers.TryGetValue(key, out var cached))
            {
                known = cached.Known;
                return cached.Image;
            }

            known = false;
            AddWaiter(key, loaded);
            if (!Loading.Add(key)) return null;
            generation = _generation;
        }

        // Invoke the loader itself on a worker: an async delegate may perform file checks or
        // start a platform asset open synchronously before reaching its first await.
        _ = Task.Run(() => LoadAsync(key, generation, load));
        return null;
    }

    private static void AddWaiter(string key, Action? loaded)
    {
        if (loaded is null) return;
        if (!Waiters.TryGetValue(key, out var list)) Waiters[key] = list = [];
        if (!list.Contains(loaded)) list.Add(loaded);
    }

    private static async Task LoadAsync(string key, int generation, Func<Task<SKImage?>> load)
    {
        SKImage? image = null;
        try { image = await load().ConfigureAwait(false); }
        catch (Exception error) when (error is not OutOfMemoryException)
        {
            AppLog.Warn("home-art", $"Could not load a Home save cover: {error.Message}");
        }

        List<Action>? waiters = null;
        lock (Gate)
        {
            Loading.Remove(key);
            Waiters.Remove(key, out waiters);
            if (generation == _generation)
            {
                Covers[key] = (image, true);
                Eviction.Enqueue(key);
                while (Covers.Count > Capacity && Eviction.TryDequeue(out var oldest))
                    Covers.Remove(oldest);
            }
        }

        if (waiters is { Count: > 0 })
            MainThread.BeginInvokeOnMainThread(() =>
            {
                foreach (var callback in waiters)
                {
                    try { callback(); }
                    catch (Exception error) when (error is not OutOfMemoryException)
                    {
                        AppLog.Warn("home-art", $"A save-cover redraw callback failed: {error.Message}");
                    }
                }
            });
        ArtInvalidator.InvalidateAll();
    }
}
