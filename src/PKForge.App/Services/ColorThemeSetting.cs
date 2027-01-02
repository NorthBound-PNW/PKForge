using PKForge.Chrome;

namespace PKForge.App.Services;

/// <summary>
/// The player's color scheme: the default blues or one of the type themes. A player setting in
/// Settings > Misc, applied before the first page is built.
/// </summary>
public static class ColorThemeSetting
{
    private const string Key = "color_theme";
    private static bool _rewardListenerAttached;

    private static ColorTheme ReadPreference() =>
        ColorThemes.ById(Preferences.Default.Get<string?>(Key, null));

    /// <summary>
    /// The stored scheme, or the default while a saved achievement reward is not yet known to be
    /// earned. The query never blocks while the achievement file is loading.
    /// </summary>
    public static ColorTheme Stored
    {
        get
        {
            var theme = ReadPreference();
            return RewardGate.IsUnlocked(theme) ? theme : ColorThemes.Default;
        }
    }

    /// <summary>
    /// Applies a free theme immediately. A saved reward theme starts from the default and is
    /// restored on the UI thread when RewardGate's background achievement snapshot is ready.
    /// </summary>
    public static void ApplyStored()
    {
        var theme = ReadPreference();
        if (theme.RewardKey is null)
        {
            ColorTheme.Apply(theme);
            return;
        }

        ColorTheme.Apply(ColorThemes.Default);
        if (!_rewardListenerAttached)
        {
            RewardGate.Changed += ApplyAfterRewardLoad;
            _rewardListenerAttached = true;
        }
        RewardGate.Warm();
        if (RewardGate.IsReady) ApplyAfterRewardLoad();
    }

    private static void ApplyAfterRewardLoad() => MainThread.BeginInvokeOnMainThread(() =>
    {
        var theme = ReadPreference();
        ColorTheme.Apply(RewardGate.IsUnlocked(theme) ? theme : ColorThemes.Default);
    });

    public static void Set(ColorTheme theme)
    {
        Preferences.Default.Set(Key, theme.Id);
        ColorTheme.Apply(theme);
    }
}
