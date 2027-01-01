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
    public static SKImage? Get(string key, string assetPath, Func<SKBitmap, SKImage?>? transform = null)
    {
        if (string.IsNullOrWhiteSpace(key) || string.IsNullOrWhiteSpace(assetPath)) return null;
        int generation;
        lock (Gate)
        {
            if (Images.TryGetValue(key, out var cached)) return cached;
            if (!Loading.Add(key)) return null;
            generation = _generation;
        }

        _ = Task.Run(async () =>
        {
            SKImage? image = null;
            try
            {
                await using var stream = await FileSystem.OpenAppPackageFileAsync(assetPath).ConfigureAwait(false);
                using var bitmap = AppBitmapDecoder.Decode(stream);
                if (bitmap is not null)
                    image = transform is null ? SKImage.FromBitmap(bitmap) : transform(bitmap);
            }
            catch (Exception error) when (error is not OutOfMemoryException)
            {
                AppLog.Warn("asset-art", $"Could not load {assetPath}: {error.Message}");
            }

            var accepted = false;
            lock (Gate)
            {
                Loading.Remove(key);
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
            if (!accepted || image is not null) ArtInvalidator.InvalidateAll();
        });
        return null;
    }
}
