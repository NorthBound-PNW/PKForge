using System.Text.Json;
using PKForge.Domain;

namespace PKForge.Infrastructure;

/// <summary>
/// <see cref="ISaveIdentityStore"/> as one small JSON file, written atomically (temp file +
/// replace) so a crash mid-write never loses every save's name. Loading is started on a worker
/// so resolving Home cannot block on this optional personalization file. A null path keeps it
/// in memory.
/// </summary>
public sealed class JsonSaveIdentityStore : ISaveIdentityStore
{
    private readonly string? _path;
    private readonly Dictionary<string, SaveIdentity> _entries = new(StringComparer.Ordinal);
    private readonly Lock _gate = new();
    private readonly Task _loadTask;
    private bool _loaded;

    public JsonSaveIdentityStore(string? path)
    {
        _path = path;
        _loaded = path is null;
        _loadTask = path is null ? Task.CompletedTask : Task.Run(LoadInBackground);
    }

    /// <summary>Completes when persisted identities have been loaded and merged into the cache.</summary>
    public Task WhenLoaded => _loadTask;

    public event Action<string>? Changed;

    /// <summary>
    /// A cache-only read. Before background load completes this may return null; each persisted
    /// entry raises Changed after it is merged so an already-visible shelf can resolve it again.
    /// </summary>
    public SaveIdentity? Get(string documentId)
    {
        lock (_gate) return _entries.GetValueOrDefault(documentId);
    }

    public void Set(SaveIdentity identity)
    {
        ArgumentNullException.ThrowIfNull(identity);
        ArgumentException.ThrowIfNullOrWhiteSpace(identity.DocumentId);
        // Set is a user-initiated durable write, not part of startup. Wait for the worker read
        // before replacing the file so an early edit cannot erase identities not loaded yet.
        EnsureLoaded();

        var clean = identity with
        {
            DisplayName = string.IsNullOrWhiteSpace(identity.DisplayName) ? null : identity.DisplayName.Trim(),
            ColorKey = SaveIdentityPalette.IsKnown(identity.ColorKey) ? identity.ColorKey : null,
            ArtKey = CustomGameArt.IsValidKey(identity.ArtKey) ? identity.ArtKey : null,
        };
        lock (_gate)
        {
            if (clean.IsEmpty) _entries.Remove(clean.DocumentId);
            else _entries[clean.DocumentId] = clean;
            Persist();
        }
        Changed?.Invoke(identity.DocumentId);
    }

    private void EnsureLoaded()
    {
        lock (_gate)
            if (_loaded) return;

        _loadTask.GetAwaiter().GetResult();
    }

    private void LoadInBackground()
    {
        var loaded = Load(_path);
        string[] changed;
        lock (_gate)
        {
            foreach (var (id, identity) in loaded)
                _entries[id] = identity;
            _loaded = true;
            changed = [.. loaded.Keys];
        }

        // A scan can finish before this small preference file has loaded. Notify outside the
        // lock so the VM can refresh identities without holding the store's cache gate.
        foreach (var id in changed) Changed?.Invoke(id);
    }

    private void Persist()
    {
        if (_path is null) return;
        try
        {
            AtomicFile.WriteText(_path, JsonSerializer.Serialize(_entries.Values.ToList()));
        }
        catch (IOException) { } // names are a convenience; never fail a scan over them
        catch (UnauthorizedAccessException) { }
    }

    private static Dictionary<string, SaveIdentity> Load(string? path)
    {
        var entries = new Dictionary<string, SaveIdentity>(StringComparer.Ordinal);
        if (path is null || !File.Exists(path)) return entries;
        try
        {
            // Entries written by older builds may carry only retired detection flags: drop them.
            foreach (var entry in JsonSerializer.Deserialize<List<SaveIdentity>>(File.ReadAllText(path)) ?? [])
                if (entry is not null && !string.IsNullOrWhiteSpace(entry.DocumentId) && !entry.IsEmpty) entries[entry.DocumentId] = entry;
        }
        catch (JsonException) { AtomicFile.KeepDamaged(path); }
        catch (NotSupportedException) { }
        catch (IOException) { }
        catch (UnauthorizedAccessException) { }
        return entries;
    }
}
