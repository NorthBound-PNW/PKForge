using SkiaSharp;

namespace PKForge.Chrome;

/// <summary>
/// The artist's egg (12×14 pixel art, <c>Resources/UI/egg/egg-*.png</c>), the one every surface
/// that shows an egg draws: the summary, the Day Care, the Poképark. Scaled by whole steps with
/// no filtering. The app says once how to read a frame (<see cref="LoadAsync"/>); each frame is
/// loaded off the render thread and kept. A completed frame asks active canvases to repaint.
/// </summary>
public static class EggSprite
{
    public const int Width = 12;
    public const int Height = 14;

    /// <summary>The egg standing still.</summary>
    public const string Still = "wobble-mid";

    /// <summary>Asynchronously reads one frame by name (for example "wobble-mid").</summary>
    public static Func<string, Task<SKImage?>>? LoadAsync { get; set; }

    /// <summary>Raised after a frame has been cached, so views that drew a placeholder can repaint.</summary>
    public static event Action? FrameLoaded;

    private static readonly Dictionary<string, SKImage?> Frames = [];
    private static readonly HashSet<string> Loading = [];
    private static readonly SKSamplingOptions Nearest = new(SKFilterMode.Nearest, SKMipmapMode.None);

    /// <summary>A cached frame, or null while it loads. A miss starts background work and returns immediately.</summary>
    public static SKImage? Get(string frame = Still)
    {
        Func<string, Task<SKImage?>>? load;
        lock (Frames)
        {
            if (Frames.TryGetValue(frame, out var cached)) return cached;
            load = LoadAsync;
            if (load is null || !Loading.Add(frame)) return null;
        }

        // Never perform package I/O or image decoding on the caller's render thread.
        _ = Task.Run(() => LoadFrameAsync(frame, load));
        return null;
    }

    private static async Task LoadFrameAsync(string frame, Func<string, Task<SKImage?>> load)
    {
        SKImage? image = null;
        try { image = await load(frame).ConfigureAwait(false); }
        catch (Exception error) when (error is not OutOfMemoryException)
        {
            // Bundled art is optional: a failed frame must not break the surface drawing it.
        }

        lock (Frames)
        {
            Loading.Remove(frame);
            Frames[frame] = image;
        }

        if (image is not null)
        {
            try { FrameLoaded?.Invoke(); }
            catch (Exception error) when (error is not OutOfMemoryException) { }
        }
    }

    /// <summary>
    /// Draws <paramref name="frame"/> as large as whole steps allow inside <paramref name="box"/>
    /// (no more than <paramref name="maxScale"/>), centred, standing on the box's bottom edge.
    /// Returns where it went, or null when the frame is not available.
    /// </summary>
    public static SKRect? Draw(SKCanvas canvas, SKRect box, string frame = Still, float maxScale = float.MaxValue, SKPaint? paint = null)
    {
        if (Get(frame) is not { } egg) return null;
        var dest = PaintKit.Fit(egg, box, maxScale);
        dest.Offset(0, box.Bottom - dest.Bottom);
        // On whole canvas units (art pixels where the canvas is scaled to them), so it never straddles.
        dest = new SKRect(MathF.Round(dest.Left), MathF.Round(dest.Top), MathF.Round(dest.Right), MathF.Round(dest.Bottom));
        canvas.DrawImage(egg, dest, Nearest, paint);
        return dest;
    }
}
