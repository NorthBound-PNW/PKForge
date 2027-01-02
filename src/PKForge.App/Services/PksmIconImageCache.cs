using PKForge.App.Theme;
using PKForge.App.Views;
using PKForge.Chrome;
using SkiaSharp;

namespace PKForge.App.Services;

/// <summary>Worker-loaded, bounded SKImage cache for the semantic PKSM icon set.</summary>
internal static class PksmIconImageCache
{
    public static SKImage? Get(
        string name,
        string tint,
        string variant,
        Action? loaded = null,
        Func<SKBitmap, SKImage?>? transform = null)
    {
        if (string.IsNullOrWhiteSpace(name)) return null;
        var key = $"pksm-icon:{ColorTheme.Version}:{name}:{tint}:{variant}";
        return AppAssetImageCache.GetGenerated(
            key,
            () => AppBitmapDecoder.Decode(PksmIcons.GetPng(name, tint)),
            transform,
            loaded);
    }
}
