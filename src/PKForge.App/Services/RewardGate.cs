using PKForge.Chrome;
using PKForge.Domain.Achievements;
using PKForge.Infrastructure;

namespace PKForge.App.Services;

/// <summary>
/// Whether an achievement reward is unlocked, using the achievement book. Earned ids are cached
/// until the book changes. The file is loaded on a worker: a saved reward theme must never make
/// App construction wait for JSON disk I/O. While the first load is pending, gated rewards are
/// conservatively reported as locked and Changed asks open pickers to repaint when the snapshot arrives.
/// </summary>
public static class RewardGate
{
    private static readonly Lock Gate = new();
    private static readonly IReadOnlySet<string> Empty = new HashSet<string>(StringComparer.Ordinal);
    private static AchievementStore? _store;
    private static IReadOnlySet<string>? _earned;
    private static Task? _loadTask;
    private static int _generation;

    /// <summary>The earned snapshot changed or its first background load completed.</summary>
    public static event Action? Changed;

    /// <summary>Whether the first earned-id snapshot has been published.</summary>
    public static bool IsReady
    {
        get { lock (Gate) return _earned is not null; }
    }

    /// <summary>Starts loading the book without waiting for it.</summary>
    public static void Warm()
    {
        lock (Gate) EnsureLoadedLocked();
    }

    /// <summary>Whether the reward under <paramref name="key"/> is unlocked. A null key gates nothing.</summary>
    public static bool IsUnlocked(string? key) => key is null || AchievementRewards.IsUnlocked(key, Earned().Contains);

    /// <summary>Whether <paramref name="theme"/> can be used: a free theme always, a reward theme once earned.</summary>
    public static bool IsUnlocked(ColorTheme theme) => IsUnlocked(theme.RewardKey);

    /// <summary>Whether the achievement <paramref name="id"/> is earned.</summary>
    public static bool IsEarned(string id) => Earned().Contains(id);

    /// <summary>
    /// What a locked reward asks for, in one short line for a notice: the first achievement it still
    /// needs, by title and description, or that a secret opens it. Null when the key gates nothing
    /// or is already unlocked.
    /// </summary>
    public static string? Requirement(string? key)
    {
        if (AchievementRewards.Find(key) is not { } reward || reward.IsEarned(IsEarned)) return null;
        var missing = reward.Requires.Select(AchievementCatalog.Find).FirstOrDefault(a => a is not null && !IsEarned(a.Id));
        if (missing is null) return null;
        return missing.Secret ? "A secret achievement opens it." : $"{missing.Title}: {missing.Description}";
    }

    /// <summary>The earned ids, or an empty snapshot while the initial worker read is still running.</summary>
    private static IReadOnlySet<string> Earned()
    {
        lock (Gate)
        {
            if (_earned is { } known) return known;
            EnsureLoadedLocked();
            return Empty;
        }
    }

    /// <summary>Called only while Gate is held. No file read or deserialization is performed here.</summary>
    private static void EnsureLoadedLocked()
    {
        if (_earned is not null || _loadTask is not null) return;
        var store = StoreLocked();
        if (store is null) return;

        var generation = _generation;
        _loadTask = Task.Run(() =>
        {
            IReadOnlySet<string> earned;
            try
            {
                earned = store.Read().Unlocks.Keys.ToHashSet(StringComparer.Ordinal);
            }
            catch (Exception error) when (error is IOException or UnauthorizedAccessException or InvalidDataException)
            {
                AppLog.Warn("rewards", $"The achievement book could not be read: {error.Message}");
                earned = Empty;
            }

            lock (Gate)
            {
                // A later book change invalidates this result. Its replacement worker owns the cache.
                if (generation != _generation) return;
                _earned = earned;
                _loadTask = null;
            }
            Changed?.Invoke();
        });
    }

    /// <summary>Resolve and subscribe once. The store itself is lightweight; only Read is disk-backed.</summary>
    private static AchievementStore? StoreLocked()
    {
        if (_store is not null) return _store;
        var store = IPlatformApplication.Current?.Services.GetService<AchievementStore>();
        if (store is null) return null;
        _store = store;
        store.Changed += OnStoreChanged;
        return store;
    }

    private static void OnStoreChanged()
    {
        lock (Gate)
        {
            _generation++;
            _earned = null;
            _loadTask = null;
            EnsureLoadedLocked();
        }
    }
}
