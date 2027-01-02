using System.Runtime.CompilerServices;

namespace PKForge.App.Services;

/// <summary>
/// The pictures kept in memory that can be read again. When Android runs short while PKForge is in the
/// background, each keeper lets go of its own.
/// </summary>
internal static class ArtMemory
{
    // Weak: a page that was closed is not kept alive by what it would let go of.
    private static readonly ConditionalWeakTable<object, Action> Keepers = new();

    /// <summary><paramref name="release"/> runs on the UI thread. It drops references and disposes nothing: a painter may still hold one.</summary>
    public static void OnTrim(object keeper, Action release) => Keepers.AddOrUpdate(keeper, release);

    /// <summary>From the UI thread.</summary>
    public static void Trim()
    {
        foreach (var (_, release) in Keepers.ToArray())
        {
            try { release(); }
            catch (Exception error) when (error is not OutOfMemoryException)
            {
                // One cache must not prevent the remaining owners from releasing their images.
                try { AppLog.Error("memory", "A picture cache failed to release on Android memory pressure", error); }
                catch (Exception loggingError) when (loggingError is not OutOfMemoryException) { }
            }
        }

        try { ArtInvalidator.InvalidateAll(); }
        catch (Exception error) when (error is not OutOfMemoryException)
        {
            try { AppLog.Warn("memory", $"Could not schedule UI repaint after trim: {error.Message}"); }
            catch (Exception loggingError) when (loggingError is not OutOfMemoryException) { }
        }

        AppLog.Info("memory", "Android is short of memory: pictures let go");
        // The pixels are native: the collector does not see their weight and would take its time.
        _ = Task.Run(static () => GC.Collect());
    }
}
