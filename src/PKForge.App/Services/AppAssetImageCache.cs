using SkiaSharp;

namespace PKForge.App.Services;

/// <summary>
/// Shared cache for packaged images requested from Skia painters. A miss starts one worker load and
/// immediately returns null; active surfaces repaint after the image is ready. Retention is bounded,
/// and memory trim drops references without disposing images a painter may still hold.
/// </summary>
internal static class AppAssetImageCache
{
    private const int Capacity = 128;
    private static readonly object Gate = new();
    private static readonly Dictionary<string, SKImage?> Images = new(StringComparer.Ordinal);
    private static readonly Queue<string> Eviction = new();
    private static readonly HashSet<string> Loading = new(StringComparer.Ordinal);
    private static readonly Dictionary<string, List<Action>> Waiters = new(StringComparer.Ordinal);
    private static int _generation;

    static AppAssetImageCache() => ArtMemory.OnTrim(Images, Trim);

    private static void Trim()
    {
        lock (Gate)
        {
            _generation++;
            Images.Clear();
            Eviction.Clear();
        }
    }

    /// <summary>
    /// Returns a cached image or null while it loads. The optional transform runs on the worker
    /// thread and must return an SKImage with pixel ownership independent of the temporary bitmap.
    /// </summary>
    public static SKImage? Get(string key, string assetPath, Func<SKBitmap, SKImage?>? transform = null, Action? loaded = null)
    {
        if (string.IsNullOrWhiteSpace(assetPath)) return null;
        // OpenAppPackageFileAsync may complete synchronously. Task.Run must wrap the invocation,
        // not merely the continuation, or package I/O can still begin on the render/UI thread.
        return GetCore(key, () => Task.Run(async () =>
        {
            await using var stream = await FileSystem.OpenAppPackageFileAsync(assetPath).ConfigureAwait(false);
            return AppBitmapDecoder.Decode(stream);
        }), transform, loaded);
    }

    /// <summary>Loads a file path on a worker; intended for row/icon art selected by user data.</summary>
    public static SKImage? GetFile(string key, string path, Func<SKBitmap, SKImage?>? transform = null, Action? loaded = null)
    {
        if (string.IsNullOrWhiteSpace(path)) return null;
        return GetCore(key, () => Task.Run(() => AppBitmapDecoder.Decode(path)), transform, loaded);
    }

    /// <summary>Runs an encoded/generated bitmap loader on a worker; callers must not do file I/O first.</summary>
    public static SKImage? GetGenerated(string key, Func<SKBitmap?> load, Func<SKBitmap, SKImage?>? transform = null, Action? loaded = null) =>
        GetCore(key, () => Task.Run(load), transform, loaded);

    private static SKImage? GetCore(string key, Func<Task<SKBitmap?>> load, Func<SKBitmap, SKImage?>? transform, Action? loaded)
    {
        if (string.IsNullOrWhiteSpace(key)) return null;
        int generation;
        lock (Gate)
        {
            if (Images.TryGetValue(key, out var cached)) return cached;
            if (Loading.Contains(key))
            {
                AddWaiter(key, loaded);
                return null;
            }
            Loading.Add(key);
            AddWaiter(key, loaded);
            generation = _generation;
        }

        _ = LoadAsync(key, generation, load, transform);
        return null;
    }

    private static void AddWaiter(string key, Action? loaded)
    {
        if (loaded is null) return;
        if (!Waiters.TryGetValue(key, out var list)) Waiters[key] = list = [];
        if (!list.Contains(loaded)) list.Add(loaded);
    }

    private static async Task LoadAsync(string key, int generation, Func<Task<SKBitmap?>> load, Func<SKBitmap, SKImage?>? transform)
    {
        SKImage? image = null;
        try
        {
            using var bitmap = await load().ConfigureAwait(false);
            if (bitmap is not null)
                image = transform is null ? SKImage.FromBitmap(bitmap) : transform(bitmap);
        }
        catch (Exception error) when (error is not OutOfMemoryException)
        {
            AppLog.Warn("asset-art", $"Could not load image cache entry {key}: {error.Message}");
        }

        List<Action>? waiters = null;
        var accepted = false;
        lock (Gate)
        {
            Loading.Remove(key);
            Waiters.Remove(key, out waiters);
            if (generation == _generation)
            {
                Images[key] = image;
                Eviction.Enqueue(key);
                while (Images.Count > Capacity && Eviction.TryDequeue(out var oldest))
                    Images.Remove(oldest);
                accepted = true;
            }
        }

        if (!accepted) image?.Dispose();
        if (waiters is { Count: > 0 })
            MainThread.BeginInvokeOnMainThread(() =>
            {
                foreach (var callback in waiters)
                {
                    try { callback(); }
                    catch (Exception error) when (error is not OutOfMemoryException)
                    {
                        AppLog.Warn("asset-art", $"An image-ready callback failed: {error.Message}");
                    }
                }
            });
        if (!accepted || image is not null) ArtInvalidator.InvalidateAll();
    }
}
