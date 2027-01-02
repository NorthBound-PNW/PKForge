
using PKForge.Domain;

namespace PKForge.App.Services;

/// <summary>
/// HaX mode, after PKHeX's: when on, pickers offer every option instead of the
/// legal subset (any ability on any mon), and the aggregate EV legality cap is lifted.
/// Per-stat limits imposed by the game's save format remain in force. Writes still go
/// through the same validate, backup, atomic pipeline.
/// Off by default: the default experience keeps people from bricking mons by accident.
/// <para>
/// HaX mode and <see cref="HardcoreMode"/> never contradict each other: Hardcore mode
/// takes precedence and keeps the aggregate EV cap in place while blocking edits.
/// </para>
/// </summary>
public static class HaXMode
{
    private const string Key = "hax_mode";

    public static bool IsOn => Preferences.Default.Get(Key, false);

    /// <summary>Applies the current HaX/Hardcore policy to the limits shown by every stat editor.</summary>
    public static TuneLimits LimitsFor(TuneLimits limits)
    {
        ArgumentNullException.ThrowIfNull(limits);
        return limits.WithHaXMode(IsOn, HardcoreMode.IsOn);
    }

    public static void Set(bool on) => Preferences.Default.Set(Key, on);
}
