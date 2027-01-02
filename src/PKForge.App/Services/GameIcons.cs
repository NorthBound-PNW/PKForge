using PKForge.Domain;
using SkiaSharp;

namespace PKForge.App.Services;

/// <summary>The games' own pictures, small enough for a list's rows and read once.</summary>
public static class GameIcons
{
    private const int Side = 128;
    private const int Capacity = 64;
    private static readonly Dictionary<string, SKImage> Made = [];
    private static readonly Queue<string> Eviction = new();
    // OfAllAsync can request dozens of source images at once. Decode one full-size source at a time;
    // the final cached 128px thumbnails are small, but their temporary originals may not be.
    private static readonly SemaphoreSlim DecodeGate = new(1, 1);
    private static int _generation;

    static GameIcons() => ArtMemory.OnTrim(Made, TrimMemory);

    private static void TrimMemory()
    {
        lock (Made)
        {
            _generation++;
            Made.Clear();
            Eviction.Clear();
        }
    }

    /// <summary>A save's picture: the player's own, else its game's; null when there is none.</summary>
    public static Task<SKImage?> OfAsync(DetectedSave? save) => save is null
        ? Task.FromResult<SKImage?>(null)
        : Task.Run(async () =>
        {
            // GameArt may synchronously test/open packaged files before its first await.
            // Start that work on a worker too; ReadAsync's bitmap decode is also worker-loaded.
            var path = await GameArt.GetIconAsync(save).ConfigureAwait(false);
            return await ReadAsync(path).ConfigureAwait(false);
        });

    public static Task<SKImage?> OfAsync(string? game) => game is null
        ? Task.FromResult<SKImage?>(null)
        : Task.Run(async () =>
        {
            var path = await GameArt.GetIconAsync(game).ConfigureAwait(false);
            return await ReadAsync(path).ConfigureAwait(false);
        });

    /// <summary>One picture a save, in their order.</summary>
    public static Task<SKImage?[]> OfAllAsync(IEnumerable<DetectedSave?> saves) => Task.WhenAll(saves.Select(OfAsync));

    public static Task<SKImage?[]> OfAllAsync(IEnumerable<string?> games) => Task.WhenAll(games.Select(OfAsync));

    private static async Task<SKImage?> ReadAsync(string? path)
    {
        if (path is null) return null;

        // Serialize the lookup, source decode, generation check and insertion together. This
        // prevents dozens of same-game rows from queueing duplicate full-size source decodes.
        return await Task.Run(async () =>
        {
            await DecodeGate.WaitAsync().ConfigureAwait(false);
            try
            {
                int generation;
                lock (Made)
                {
                    if (Made.TryGetValue(path, out var cached)) return cached;
                    generation = _generation;
                }

                var image = Read(path);
                if (image is null) return null;

                lock (Made)
                {
                    if (generation != _generation)
                    {
                        image.Dispose();
                        return null;
                    }

                    if (Made.TryGetValue(path, out var known))
                    {
                        image.Dispose();
                        return known;
                    }

                    Made[path] = image;
                    Eviction.Enqueue(path);
                    while (Made.Count > Capacity && Eviction.TryDequeue(out var oldest))
                        Made.Remove(oldest);
                    return image;
                }
            }
            finally { DecodeGate.Release(); }
        }).ConfigureAwait(false);
    }

    private static SKImage? Read(string path)
    {
        try
        {
            using var whole = AppBitmapDecoder.Decode(path);
            if (whole is null) return null;
            var k = Math.Min(1f, Side / (float)Math.Max(whole.Width, whole.Height));
            if (k >= 1) return SKImage.FromBitmap(whole);
            using var small = whole.Resize(new SKImageInfo(Math.Max(1, (int)(whole.Width * k)), Math.Max(1, (int)(whole.Height * k))),
                new SKSamplingOptions(SKFilterMode.Linear, SKMipmapMode.Linear));
            return small is null ? null : SKImage.FromBitmap(small);
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException)
        {
            return null; // the row does without
        }
    }
}
