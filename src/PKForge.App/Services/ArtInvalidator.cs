using SkiaSharp.Views.Maui.Controls;

namespace PKForge.App.Services;

/// <summary>
/// Weak registry of surfaces that have painted. Shared art can finish loading off-thread and
/// repaint active CPU/GPU canvases without retaining pages that have been closed.
/// </summary>
internal static class ArtInvalidator
{
    private static readonly object Gate = new();
    private static readonly List<WeakReference<SKCanvasView>> Canvases = [];
    private static readonly List<WeakReference<SKGLView>> GlCanvases = [];

    public static void Register(object? sender)
    {
        lock (Gate)
        {
            if (sender is SKCanvasView canvas)
            {
                Prune(Canvases);
                if (!Canvases.Any(item => item.TryGetTarget(out var known) && ReferenceEquals(known, canvas)))
                    Canvases.Add(new(canvas));
            }
            else if (sender is SKGLView gl)
            {
                Prune(GlCanvases);
                if (!GlCanvases.Any(item => item.TryGetTarget(out var known) && ReferenceEquals(known, gl)))
                    GlCanvases.Add(new(gl));
            }
        }
    }

    public static void InvalidateAll()
    {
        MainThread.BeginInvokeOnMainThread(() =>
        {
            SKCanvasView[] canvases;
            SKGLView[] glCanvases;
            lock (Gate)
            {
                canvases = Live(Canvases);
                glCanvases = Live(GlCanvases);
            }

            foreach (var canvas in canvases)
                try { canvas.InvalidateSurface(); }
                catch (Exception error) when (error is ObjectDisposedException or InvalidOperationException) { }
            foreach (var canvas in glCanvases)
                try { canvas.InvalidateSurface(); }
                catch (Exception error) when (error is ObjectDisposedException or InvalidOperationException) { }
        });
    }

    private static T[] Live<T>(List<WeakReference<T>> list) where T : class
    {
        Prune(list);
        return list.Select(item => item.TryGetTarget(out var target) ? target : null)
            .Where(target => target is not null).Cast<T>().ToArray();
    }

    private static void Prune<T>(List<WeakReference<T>> list) where T : class =>
        list.RemoveAll(item => !item.TryGetTarget(out _));
}
