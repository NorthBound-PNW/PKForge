using System;
using System.Reflection;
using Microsoft.Maui.Controls;

namespace PKForge.App.Services;

/// <summary>
/// Reads the navigation reason consistently across the MAUI 9 isolation build and MAUI 10.
/// MAUI 9 keeps NavigatedFromEventArgs.NavigationType internal; MAUI 10 exposes it publicly.
/// The reflected path is only compiled for the temporary MAUI 9 diagnostic.
/// </summary>
internal static class NavigatedFromCompat
{
#if PKFORGE_MAUI9_COMPAT
    private static readonly PropertyInfo NavigationTypeProperty =
        typeof(NavigatedFromEventArgs).GetProperty(
            "NavigationType",
            BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic)
        ?? throw new MissingMemberException(
            typeof(NavigatedFromEventArgs).FullName,
            "NavigationType");
#endif

    public static bool IsPush(NavigatedFromEventArgs args) =>
        Is(args, "Push");

    public static bool IsPopOrPopToRootOrRemove(NavigatedFromEventArgs args) =>
        Is(args, "Pop", "PopToRoot", "Remove");

    private static bool Is(NavigatedFromEventArgs args, params string[] expected)
    {
        ArgumentNullException.ThrowIfNull(args);
        var actual = GetNavigationTypeName(args);
        foreach (var candidate in expected)
        {
            if (string.Equals(actual, candidate, StringComparison.Ordinal))
                return true;
        }

        return false;
    }

    private static string? GetNavigationTypeName(NavigatedFromEventArgs args)
    {
#if PKFORGE_MAUI9_COMPAT
        return NavigationTypeProperty.GetValue(args)?.ToString();
#else
        return args.NavigationType.ToString();
#endif
    }
}
