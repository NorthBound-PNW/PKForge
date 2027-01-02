#if PKFORGE_MAUI9_COMPAT
using System.Threading.Tasks;

namespace Microsoft.Maui.Controls;

/// <summary>
/// Source-compatibility bridge for the MAUI 9 startup-isolation diagnostic.
/// MAUI 10 renamed these VisualElement animation extensions with an Async suffix;
/// MAUI 9 exposes the same <c>Task&lt;bool&gt;</c> operations under their original names.
/// This file is not compiled when the supported MAUI 10 package line is selected.
/// </summary>
internal static class PkForgeMaui9AnimationCompat
{
    public static Task<bool> FadeToAsync(
        this VisualElement view,
        double opacity,
        uint length = 250,
        Easing? easing = null) =>
        view.FadeTo(opacity, length, easing);

    public static Task<bool> TranslateToAsync(
        this VisualElement view,
        double x,
        double y,
        uint length = 250,
        Easing? easing = null) =>
        view.TranslateTo(x, y, length, easing);

    public static Task<bool> ScaleToAsync(
        this VisualElement view,
        double scale,
        uint length = 250,
        Easing? easing = null) =>
        view.ScaleTo(scale, length, easing);
}
#endif
