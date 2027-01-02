using System.Runtime.CompilerServices;
using PKForge.App.Services;
using PKForge.Chrome;
using SkiaSharp;

namespace PKForge.App.Views;

/// <summary>A picture and the part of it that is drawn; <paramref name="Large"/> when its pixels are twice too fine for a sprite.</summary>
internal sealed record GiftPicture(SKImage Image, SKRect Drawn, bool Large = false);

/// <summary>Mystery Gift's pictures: the artist's bow, the flags, the egg, the items and the games' icons, each read once.</summary>
internal static class GiftArt
{
    private static readonly ConditionalWeakTable<SKBitmap, SKImage> Images = new();

    /// <summary>One image per cached bitmap: turning the ribbon never wraps a sprite again.</summary>
    public static SKImage ImageOf(SKBitmap bitmap)
    {
        if (Images.TryGetValue(bitmap, out var image)) return image;
        bitmap.SetImmutable();
        image = SKImage.FromBitmap(bitmap);
        Images.AddOrUpdate(bitmap, image);
        return image;
    }

    // ── Bundled ────────────────────────────────────────────────────────────

    private static readonly string[] Languages = ["JPN", "ENG", "FRE", "ITA", "GER", "SPA", "KOR", "CHS", "CHT"];
    private static readonly Dictionary<string, SKImage?> Bundled = new(StringComparer.Ordinal);
    private static readonly SemaphoreSlim BundledPreloadGate = new(1, 1);
    private static int _bundledGeneration;
    private static int _preloadQueued;
    private static bool _eggLoaded;
    private static GiftPicture? _egg;

    /// <summary>Reads the flags, the bow and the egg once, off the UI thread.</summary>
    public static async Task PreloadAsync()
    {
        await BundledPreloadGate.WaitAsync().ConfigureAwait(false);
        try
        {
            int generation;
            lock (Bundled) generation = _bundledGeneration;

            foreach (var name in Languages.Select(l => "flag-" + l.ToLowerInvariant()).Append("ribbon"))
            {
                lock (Bundled)
                    if (Bundled.ContainsKey(name)) continue;

                SKImage? image = null;
                var bitmap = await ReadAsync($"ui/gift/{name}.png").ConfigureAwait(false);
                if (bitmap is not null)
                {
                    try { image = SKImage.FromBitmap(bitmap); }
                    finally { bitmap.Dispose(); }
                }

                var accepted = false;
                lock (Bundled)
                {
                    if (generation == _bundledGeneration)
                    {
                        Bundled[name] = image;
                        accepted = true;
                    }
                }
                if (!accepted) image?.Dispose();
            }

            bool loadEgg;
            lock (Bundled) loadEgg = !_eggLoaded;
            if (loadEgg)
            {
                SKImage? image = null;
                SKRect drawn = default;
                var bitmap = await ReadAsync("ui/items/mystery-egg.png").ConfigureAwait(false);
                if (bitmap is not null)
                {
                    try
                    {
                        drawn = Opaque(bitmap);
                        image = SKImage.FromBitmap(bitmap);
                    }
                    finally { bitmap.Dispose(); }
                }

                var accepted = false;
                lock (Bundled)
                {
                    if (generation == _bundledGeneration && !_eggLoaded)
                    {
                        _egg = image is null ? null : new GiftPicture(image, drawn);
                        _eggLoaded = true;
                        accepted = true;
                    }
                }
                if (!accepted) image?.Dispose();
            }
        }
        finally
        {
            BundledPreloadGate.Release();
            ArtInvalidator.InvalidateAll();
        }
    }

    private static void EnsureBundledPreload()
    {
        if (Interlocked.CompareExchange(ref _preloadQueued, 1, 0) != 0) return;
        _ = Task.Run(async () =>
        {
            try { await PreloadAsync().ConfigureAwait(false); }
            catch (Exception error) when (error is not OutOfMemoryException)
            {
                AppLog.Warn("gift-art", $"Could not preload bundled Mystery Gift images: {error.Message}");
            }
            finally { Volatile.Write(ref _preloadQueued, 0); }
        });
    }

    private static async Task<SKBitmap?> ReadAsync(string path)
    {
        try
        {
            await using var stream = await FileSystem.OpenAppPackageFileAsync(path);
            return AppBitmapDecoder.Decode(stream);
        }
        catch (Exception error) when (error is IOException or FileNotFoundException) { return null; }
    }

    private static SKRect Opaque(SKBitmap bitmap)
    {
        var drawn = StoragePaint.OpaqueBounds(bitmap, new SKRectI(0, 0, bitmap.Width, bitmap.Height));
        return drawn.Width > 0 && drawn.Height > 0 ? drawn : SKRect.Create(bitmap.Width, bitmap.Height);
    }

    public static SKImage? Flag(string tag)
    {
        var key = "flag-" + tag.ToLowerInvariant();
        lock (Bundled)
            if (Bundled.TryGetValue(key, out var image)) return image;
        EnsureBundledPreload();
        return null;
    }

    /// <summary>The artist's bow.</summary>
    public static SKImage? Bow
    {
        get
        {
            lock (Bundled)
                if (Bundled.TryGetValue("ribbon", out var image)) return image;
            EnsureBundledPreload();
            return null;
        }
    }

    public static GiftPicture? Egg
    {
        get
        {
            lock (Bundled)
                if (_eggLoaded) return _egg;
            EnsureBundledPreload();
            return null;
        }
    }

    // ── Items ──────────────────────────────────────────────────────────────

    private const int ItemCacheCapacity = 128;
    private static readonly Dictionary<string, (GiftPicture? Art, SKColor Colour)> Items = new(StringComparer.Ordinal);
    private static readonly Queue<string> ItemEviction = new();
    private static readonly Dictionary<string, List<Action>> ItemsLoading = new(StringComparer.Ordinal);
    private static int _itemsGeneration;

    /// <summary>How many items were read: a picture made of them is out of date when it moves.</summary>
    public static int Version => _version;
    private static int _version;

    /// <summary>An item's picture, or null while it loads or when it has none.</summary>
    public static GiftPicture? Item(string name, Action loaded) => Read(name, loaded).Art;

    /// <summary>The colour an item brings to its ribbon: its most vivid one, darkened.</summary>
    public static SKColor ItemColour(string name, Action loaded) => Read(name, loaded) is { Art: not null } known ? known.Colour : GiftInk.Dyes[0];

    private static (GiftPicture? Art, SKColor Colour) Read(string name, Action loaded)
    {
        int generation;
        lock (Items)
        {
            if (Items.TryGetValue(name, out var known)) return known;
            if (ItemsLoading.TryGetValue(name, out var waiting))
            {
                if (!waiting.Contains(loaded)) waiting.Add(loaded);
                return default;
            }
            ItemsLoading[name] = [loaded];
            generation = _itemsGeneration;
        }

        _ = Task.Run(async () =>
        {
            GiftPicture? art = null;
            var colour = SKColors.Transparent;
            try
            {
                if (await ItemArt.GetAsync(name).ConfigureAwait(false) is { } path && File.Exists(path))
                {
                    SKBitmap? decoded = AppBitmapDecoder.Decode(path);
                    SKBitmap? bitmap = null;
                    try
                    {
                        if (decoded is not null)
                        {
                            bitmap = Small(decoded);
                            decoded = null; // Small takes ownership of the original, even when it returns a reduced copy.
                            art = new GiftPicture(SKImage.FromBitmap(bitmap), Opaque(bitmap));
                            colour = Vivid(bitmap);
                        }
                    }
                    finally
                    {
                        decoded?.Dispose();
                        bitmap?.Dispose();
                    }
                }
            }
            catch (Exception error) when (error is not OutOfMemoryException)
            {
                AppLog.Warn("gift-art", $"Could not load item art {name}: {error.Message}");
            }

            List<Action>? waiters = null;
            var accepted = false;
            lock (Items)
            {
                if (generation == _itemsGeneration)
                {
                    Items[name] = (art, colour);
                    if (art is not null) _version++;
                    ItemEviction.Enqueue(name);
                    while (Items.Count > ItemCacheCapacity && ItemEviction.TryDequeue(out var oldest))
                        Items.Remove(oldest);
                    ItemsLoading.Remove(name, out waiters);
                    accepted = true;
                }
            }

            if (!accepted) art?.Image.Dispose();
            else if (waiters is { Count: > 0 })
                MainThread.BeginInvokeOnMainThread(() => { foreach (var callback in waiters) callback(); });
        });
        return default;
    }

    /// <summary>
    /// The newer items' art is drawn four times finer than the box sprites it sits among: those are brought to the
    /// same size once, when read. Sprites of the usual size are left as they are.
    /// </summary>
    internal static SKBitmap Small(SKBitmap art)
    {
        const int usual = 32, side = 26;
        var drawn = Opaque(art);
        var large = Math.Max(drawn.Width, drawn.Height);
        if (large <= usual) return art;
        var (w, h) = (Math.Max(1, (int)MathF.Round(drawn.Width * side / large)), Math.Max(1, (int)MathF.Round(drawn.Height * side / large)));
        using var cut = new SKBitmap(new SKImageInfo((int)drawn.Width, (int)drawn.Height, SKColorType.Rgba8888, SKAlphaType.Premul));
        using (var canvas = new SKCanvas(cut)) canvas.DrawBitmap(art, -drawn.Left, -drawn.Top);
        var small = new SKBitmap(new SKImageInfo(w, h, SKColorType.Rgba8888, SKAlphaType.Premul));
        cut.ScalePixels(small, new SKSamplingOptions(SKFilterMode.Linear, SKMipmapMode.Linear));
        art.Dispose();
        return small;
    }

    private static SKColor Vivid(SKBitmap bitmap)
    {
        var (best, colour) = (float.MinValue, GiftInk.Dyes[0]);
        foreach (var p in bitmap.Pixels)
        {
            if (p.Alpha <= 128) continue;
            var (high, low) = (Math.Max(p.Red, Math.Max(p.Green, p.Blue)), Math.Min(p.Red, Math.Min(p.Green, p.Blue)));
            var score = high - low - Math.Abs((p.Red + p.Green + p.Blue) / 3f - 130) * 0.5f;
            if (score > best) (best, colour) = (score, p);
        }
        return GiftInk.Mix(colour, GiftInk.Dark, 0.38f);
    }

    // ── Games ──────────────────────────────────────────────────────────────

    private const int GameIconCacheCapacity = 32;
    private static readonly Dictionary<string, SKImage?> GameIcons = new(StringComparer.OrdinalIgnoreCase);
    private static readonly Queue<string> GameIconEviction = new();
    private static readonly Dictionary<string, List<Action>> GameIconsLoading = new(StringComparer.OrdinalIgnoreCase);
    private static int _gameIconsGeneration;

    static GiftArt()
    {
        ArtMemory.OnTrim(Bundled, TrimBundled);
        ArtMemory.OnTrim(Items, TrimItems);
        ArtMemory.OnTrim(GameIcons, TrimGameIcons);
    }

    private static void TrimBundled()
    {
        lock (Bundled)
        {
            _bundledGeneration++;
            Bundled.Clear();
            _egg = null;
            _eggLoaded = false;
        }
        ArtInvalidator.InvalidateAll();
    }

    private static void TrimItems()
    {
        Action[] waiters;
        lock (Items)
        {
            _itemsGeneration++;
            Items.Clear();
            ItemEviction.Clear();
            waiters = [.. ItemsLoading.Values.SelectMany(values => values).Distinct()];
            ItemsLoading.Clear();
            _version++;
        }
        foreach (var waiter in waiters) MainThread.BeginInvokeOnMainThread(waiter);
    }

    private static void TrimGameIcons()
    {
        Action[] waiters;
        lock (GameIcons)
        {
            _gameIconsGeneration++;
            GameIcons.Clear();
            GameIconEviction.Clear();
            waiters = [.. GameIconsLoading.Values.SelectMany(values => values).Distinct()];
            GameIconsLoading.Clear();
        }
        foreach (var waiter in waiters) MainThread.BeginInvokeOnMainThread(waiter);
    }

    /// <summary>A game's icon without its baked rounded frame, or null while it loads.</summary>
    public static SKImage? GameIcon(string game, Action loaded)
    {
        int generation;
        lock (GameIcons)
        {
            if (GameIcons.TryGetValue(game, out var known)) return known;
            if (GameIconsLoading.TryGetValue(game, out var waiting))
            {
                if (!waiting.Contains(loaded)) waiting.Add(loaded);
                return null;
            }
            GameIconsLoading[game] = [loaded];
            generation = _gameIconsGeneration;
        }

        _ = Task.Run(async () =>
        {
            SKImage? image = null;
            try
            {
                if (await GameArt.GetIconAsync(game).ConfigureAwait(false) is { } path)
                {
                    using var bitmap = AppBitmapDecoder.Decode(path);
                    if (bitmap is not null)
                    {
                        var cut = (int)Math.Round(bitmap.Width * 0.102);
                        using var whole = SKImage.FromBitmap(bitmap);
                        image = whole.Subset(new SKRectI(cut, cut, bitmap.Width - cut, bitmap.Height - cut));
                    }
                }
            }
            catch (Exception error) when (error is not OutOfMemoryException)
            {
                AppLog.Warn("gift-art", $"Could not load game icon {game}: {error.Message}");
            }

            List<Action>? waiters = null;
            var accepted = false;
            lock (GameIcons)
            {
                if (generation == _gameIconsGeneration)
                {
                    GameIcons[game] = image;
                    GameIconEviction.Enqueue(game);
                    while (GameIcons.Count > GameIconCacheCapacity && GameIconEviction.TryDequeue(out var oldest))
                        GameIcons.Remove(oldest);
                    GameIconsLoading.Remove(game, out waiters);
                    accepted = true;
                }
            }
            if (!accepted) image?.Dispose();
            else if (waiters is { Count: > 0 })
                MainThread.BeginInvokeOnMainThread(() => { foreach (var callback in waiters) callback(); });
        });
        return null;
    }

    private static readonly Dictionary<string, string> Short = new(StringComparer.Ordinal)
    {
        ["Diamond"] = "D", ["Pearl"] = "P", ["Platinum"] = "Pt", ["HeartGold"] = "HG", ["SoulSilver"] = "SS", ["Black"] = "B", ["White"] = "W", ["Black 2"] = "B2", ["White 2"] = "W2",
        ["Omega Ruby"] = "OR", ["Alpha Sapphire"] = "AS", ["Sun"] = "S", ["Moon"] = "M", ["Ultra Sun"] = "US", ["Ultra Moon"] = "UM", ["Sword"] = "Sw", ["Shield"] = "Sh",
        ["Brilliant Diamond"] = "BD", ["Shining Pearl"] = "SP", ["Legends Arceus"] = "LA", ["Let's Go Pikachu"] = "LGP", ["Let's Go Eevee"] = "LGE", ["Scarlet"] = "S", ["Violet"] = "V", ["Legends Z-A"] = "ZA",
    };

    /// <summary>What a card's games are called: their names for one or two, their initials for more.</summary>
    public static string GamesName(string code) => GamesOf(code) switch
    {
        [] => code, { Count: <= 2 } few => string.Join(", ", few), var many => string.Join(" ", many.Select(g => Short.GetValueOrDefault(g, g))),
    };

    /// <summary>The initials of games named in full, for a narrow place; any other text as it is.</summary>
    public static string Initials(string title)
    {
        var games = title.Split(", ");
        return games.All(Short.ContainsKey) ? string.Join(" ", games.Select(g => Short[g])) : title;
    }

    // Longest first, so "B2W2" is never read as "B2" and "W2".
    private static readonly (string Code, string[] Games)[] GameCodes =
    [
        ("DPPT", ["Diamond", "Pearl", "Platinum"]), ("HGSS", ["HeartGold", "SoulSilver"]), ("B2W2", ["Black 2", "White 2"]),
        ("ORAS", ["Omega Ruby", "Alpha Sapphire"]), ("USUM", ["Ultra Sun", "Ultra Moon"]), ("LGPE", ["Let's Go Pikachu", "Let's Go Eevee"]),
        ("SWSH", ["Sword", "Shield"]), ("BDSP", ["Brilliant Diamond", "Shining Pearl"]), ("BW2", ["Black 2", "White 2"]),
        ("PLA", ["Legends Arceus"]), ("ZA", ["Legends Z-A"]), ("DP", ["Diamond", "Pearl"]), ("PT", ["Platinum"]), ("BW", ["Black", "White"]),
        ("XY", ["X", "Y"]), ("SM", ["Sun", "Moon"]), ("SV", ["Scarlet", "Violet"]),
        ("HG", ["HeartGold"]), ("SS", ["SoulSilver"]), ("B2", ["Black 2"]), ("W2", ["White 2"]), ("OR", ["Omega Ruby"]), ("AS", ["Alpha Sapphire"]),
        ("US", ["Ultra Sun"]), ("UM", ["Ultra Moon"]), ("SW", ["Sword"]), ("SH", ["Shield"]), ("BD", ["Brilliant Diamond"]), ("SP", ["Shining Pearl"]), ("LA", ["Legends Arceus"]),
        ("D", ["Diamond"]), ("P", ["Pearl"]), ("B", ["Black"]), ("W", ["White"]), ("X", ["X"]), ("Y", ["Y"]),
    ];

    /// <summary>The games a card's event file names ("B2W2", "BWB2W2"), as the shelf names them; empty when unknown.</summary>
    public static IReadOnlyList<string> GamesOf(string? code)
    {
        var text = (code ?? "").ToUpperInvariant();
        var games = new List<string>();
        var i = 0;
        while (i < text.Length)
        {
            var match = GameCodes.FirstOrDefault(g => string.CompareOrdinal(text, i, g.Code, 0, g.Code.Length) == 0);
            if (match.Code is null) return [];
            foreach (var game in match.Games)
                if (!games.Contains(game)) games.Add(game);
            i += match.Code.Length;
        }
        return games;
    }
}
