using PKForge.App.Services;
using PKForge.App.Theme;
using PKForge.Chrome;
using SkiaSharp;
using SkiaSharp.Views.Maui.Controls;

namespace PKForge.App.Views;

/// <summary>
/// A PKSM icon card: layered navy tile, bundled pixel icon as hero, pixel label beneath.
/// </summary>
public sealed class DsCard : Grid
{
    private readonly SKCanvasView _bg;
    private bool _selected;

    public Action? Tapped { get; set; }

    public DsCard(string icon, string label, double height = 88)
    {
        HeightRequest = height;

        _bg = new SKCanvasView { InputTransparent = true };
        _bg.PaintSurface += PaintGuard.Wrap("DsKit _bg", (_, a) => DrawTile(a.Surface.Canvas, a.Info, _selected));

        var text = new Label
        {
            Text = label, FontFamily = DsChrome.PixelFont, FontSize = 15, TextColor = UiTokens.Ink0,
            VerticalTextAlignment = TextAlignment.Center, LineBreakMode = LineBreakMode.WordWrap, MaxLines = 2,
            HorizontalTextAlignment = TextAlignment.Center,
        };

        var row = new VerticalStackLayout
        {
            Padding = new Thickness(12, 9, 12, 11), Spacing = 7, VerticalOptions = LayoutOptions.Center,
            Children = { PksmIcons.Icon(icon, 36, PksmIcons.Ink), text },
        };

        Children.Add(_bg);
        Children.Add(row);

        var tap = new TapGestureRecognizer();
        tap.Tapped += (_, _) => TouchGuard.Run("DsKit.Tile", () => Tapped?.Invoke());
        GestureRecognizers.Add(tap);
    }

    public bool Selected
    {
        get => _selected;
        set
        {
            if (_selected == value) return;
            _selected = value;
            _bg.InvalidateSurface();
            // The Nintendo focus pop: a short spring scale, never a slow fade. Without
            // decorative motion the selected tile is simply the larger one.
            if (!Services.MotionSetting.Decorative) Scale = _selected ? 1.05 : 1.0;
            else _ = _selected
                ? this.ScaleToAsync(1.05, 130, Easing.SpringOut)
                : this.ScaleToAsync(1.0, 110, Easing.CubicOut);
        }
    }

    private NewsTag? _news;

    /// <summary>The gold tag in the top-left corner: what waits behind the tile, or nothing.</summary>
    public void ShowNews(string? text)
    {
        if (_news is null)
        {
            if (string.IsNullOrEmpty(text)) return;
            _news = new NewsTag { Margin = new Thickness(6, 6, 0, 0) };
            Children.Add(_news);
        }
        _news.Text = text;
    }

    /// <summary>Shows the pad key that opens this tile in its top-right corner.</summary>
    public void ShowKey(string glyph)
    {
        var key = Kit.GlyphKey(glyph);
        key.InputTransparent = true;
        key.HorizontalOptions = LayoutOptions.End;
        key.VerticalOptions = LayoutOptions.Start;
        key.Margin = new Thickness(0, 6, 6, 0);
        Children.Add(key);
    }

    /// <summary>The resting menu tile; the cobalt selected look when chosen.</summary>
    internal static void DrawTile(SKCanvas canvas, SKImageInfo info, bool selected)
    {
        canvas.Clear(SKColors.Transparent);
        var d = (float)DeviceDisplay.MainDisplayInfo.Density;
        canvas.Save();
        canvas.Scale(d);
        var r = new SKRect(0.5f, 0.5f, info.Width / d - 0.5f, info.Height / d - 0.5f);
        if (selected) PksmPaint.SelectedButton(canvas, r, 6);
        else PksmPaint.BlackButton(canvas, r, 6);
        canvas.Restore();
    }
}

/// <summary>A gold slanted tag that says something waits behind what it sits on: "3 new", "Egg".</summary>
public sealed class NewsTag : SKCanvasView
{
    private const float Tall = 18f, TextSize = 12f, Slant = 4f, Room = 9f;
    // A sticker: the same bright gold and near-black ink in every theme, light ones included.
    private static readonly SKColor Gold = new(0xFF, 0xCE, 0x46), Ink = new(0x14, 0x16, 0x22);
    private string? _text;

    public NewsTag()
    {
        InputTransparent = true;
        IsVisible = false;
        HorizontalOptions = LayoutOptions.Start;
        VerticalOptions = LayoutOptions.Start;
        HeightRequest = Tall;
        PaintSurface += PaintGuard.Wrap("NewsTag", (_, a) => Paint(a.Surface.Canvas, a.Info));
    }

    public string? Text
    {
        get => _text;
        set
        {
            if (_text == value) return;
            _text = value;
            IsVisible = !string.IsNullOrEmpty(value);
            if (!IsVisible) return;
            WidthRequest = Math.Ceiling(SummaryInk.Width(value!, TextSize) + 2 * Room);
            InvalidateSurface();
        }
    }

    private void Paint(SKCanvas c, SKImageInfo info)
    {
        c.Clear(SKColors.Transparent);
        if (string.IsNullOrEmpty(_text)) return;
        var u = info.Height / Tall;
        c.Save();
        c.Scale(u);
        var w = info.Width / u;
        const float rim = 1.5f;
        using var path = new SKPath();
        path.MoveTo(rim / 2 + Slant, rim / 2);
        path.LineTo(w - rim / 2, rim / 2);
        path.LineTo(w - rim / 2 - Slant, Tall - rim / 2);
        path.LineTo(rim / 2, Tall - rim / 2);
        path.Close();
        using var fill = new SKPaint { IsAntialias = true, Color = Gold };
        using var edge = new SKPaint { IsAntialias = true, Style = SKPaintStyle.Stroke, StrokeWidth = rim, StrokeJoin = SKStrokeJoin.Miter, Color = Ink };
        c.DrawPathPx(path, fill);
        c.DrawPathPx(path, edge);
        SummaryInk.Draw(c, _text, w / 2, SummaryInk.Center(Tall / 2, TextSize), TextSize, Ink, align: SKTextAlign.Center);
        c.Restore();
    }
}

/// <summary>The status strip's time, in the device's 12 or 24 hour style, kept to the minute.</summary>
public sealed class StatusClock : Label
{
    private bool _shown;

    public StatusClock()
    {
        App.Trace("StatusClock ctor enter");
        FontFamily = DsChrome.PixelFont;
        FontSize = UiTokens.TextBody;
        TextColor = UiTokens.Ink0;
        VerticalTextAlignment = TextAlignment.Center;
        App.Trace("StatusClock initial Refresh enter");
        Refresh();
        App.Trace("StatusClock initial Refresh done");
        Loaded += (_, _) =>
        {
            _shown = true;
            Refresh();
            // Every few seconds, so a new minute shows within moments of starting.
            Dispatcher.StartTimer(TimeSpan.FromSeconds(5), () =>
            {
                if (_shown) Refresh();
                return _shown;
            });
        };
        Unloaded += (_, _) => _shown = false;
    }

    private void Refresh()
    {
        App.Trace("StatusClock Format enter");
        var text = DeviceTime.ClockText;
        App.Trace("StatusClock Format done");
        if (Text != text) Text = text;
    }

    /// <summary>Formats an already supplied time using the device's 12- or 24-hour preference.</summary>
    public static string Format(DateTime at)
    {
#if ANDROID
        try
        {
            if (Android.Text.Format.DateFormat.Is24HourFormat(Android.App.Application.Context))
                return at.ToString("HH:mm", System.Globalization.CultureInfo.InvariantCulture);
            return at.ToString("h:mm tt", System.Globalization.CultureInfo.InvariantCulture);
        }
        catch (Java.Lang.Exception error)
        {
            App.Trace($"StatusClock Is24HourFormat failed: {error.GetType().Name}");
        }
#endif
        return at.ToString("t", System.Globalization.CultureInfo.CurrentCulture);
    }

}

/// <summary>The ▶ (or ◀) at a shelf's edge while more of it waits that way.</summary>
public sealed class ShelfArrow : SKCanvasView
{
    private readonly int _direction;

    public ShelfArrow(int direction)
    {
        _direction = direction;
        WidthRequest = 14;
        HeightRequest = 24;
        IsVisible = false;
        PaintSurface += PaintGuard.Wrap("ShelfArrow", (_, a) => Paint(a.Surface.Canvas, a.Info));
    }

    private void Paint(SKCanvas c, SKImageInfo info)
    {
        c.Clear(SKColors.Transparent);
        var u = info.Width / 14f;
        var (back, tip) = _direction > 0 ? (2.5f * u, 11.5f * u) : (11.5f * u, 2.5f * u);
        using var path = new SKPath();
        path.MoveTo(back, 2.5f * u);
        path.LineTo(tip, info.Height / 2f);
        path.LineTo(back, info.Height - 2.5f * u);
        path.Close();
        using var fill = new SKPaint { IsAntialias = true, Color = Pksm.SelectBorder };
        using var rim = new SKPaint { IsAntialias = true, Style = SKPaintStyle.Stroke, StrokeWidth = 3f * u, StrokeJoin = SKStrokeJoin.Round, Color = MenuPaint.Outline };
        c.DrawPathPx(path, rim);
        c.DrawPathPx(path, fill);
    }
}

/// <summary>
/// The status strip's battery: the device's own charge, read when it shows and once a minute
/// after. Red when low and not charging; full where the level can't be read. Drawn smooth in
/// both looks, like a phone's own battery.
/// </summary>
public sealed class BatteryGauge : SKCanvasView
{
    private const long RefreshIntervalMs = 60_000;
    private static readonly object BatteryGate = new();
    private static double _level = 1;
    private static bool _charging;
    private static long _lastReadAt;
    private static int _readQueued;
    private bool _shown;

    public BatteryGauge()
    {
        WidthRequest = 26;
        HeightRequest = 13;
        InputTransparent = true;
        PaintSurface += PaintGuard.Wrap("BatteryGauge", (_, a) => Paint(a.Surface.Canvas, a.Info));
        Loaded += (_, _) =>
        {
            _shown = true;
            Refresh();
            Dispatcher.StartTimer(TimeSpan.FromMinutes(1), () =>
            {
                if (_shown) Refresh();
                return _shown;
            });
        };
        Unloaded += (_, _) => _shown = false;
    }

    private void Refresh() => RequestRefresh();

    /// <summary>
    /// BatteryManager's sticky broadcast is a synchronous Android binder call. Coalesce refreshes
    /// and perform it on a worker; a paint callback only reads the last tiny cached snapshot.
    /// </summary>
    private static void RequestRefresh()
    {
        lock (BatteryGate)
        {
            var now = Environment.TickCount64;
            if (_lastReadAt != 0 && now - _lastReadAt < RefreshIntervalMs) return;
        }
        if (Interlocked.CompareExchange(ref _readQueued, 1, 0) != 0) return;

        _ = Task.Run(() =>
        {
            try
            {
                App.Trace("BatteryGauge background Read enter");
                var (level, charging) = Read();
                lock (BatteryGate)
                {
                    _level = level;
                    _charging = charging;
                    _lastReadAt = Environment.TickCount64;
                }
                App.Trace($"BatteryGauge background Read done: level={level:F2}, charging={charging}");
            }
            catch (Exception error) when (error is not OutOfMemoryException)
            {
                lock (BatteryGate) _lastReadAt = Environment.TickCount64;
                AppLog.Warn("battery", $"Could not refresh the battery indicator: {error.Message}");
            }
            finally
            {
                Interlocked.Exchange(ref _readQueued, 0);
                ArtInvalidator.InvalidateAll();
            }
        });
    }

    private static (double Level, bool Charging) Snapshot()
    {
        lock (BatteryGate) return (_level, _charging);
    }

    private void Paint(SKCanvas c, SKImageInfo info)
    {
        c.Clear(SKColors.Transparent);
        var (level, charging) = Snapshot();
        Paint(c, info.Height, level, level <= 0.15 && !charging);
    }

    /// <summary>The last sampled battery level, drawn without a system call in the render path.</summary>
    internal static void PaintNow(SKCanvas c)
    {
        RequestRefresh();
        var (level, charging) = Snapshot();
        Paint(c, 13, level, level <= 0.15 && !charging);
    }

    private static void Paint(SKCanvas c, float height, double level, bool low)
    {
        var unit = height / 13f;
        var stroke = 1.5f * unit;
        using var line = new SKPaint { IsAntialias = true, Style = SKPaintStyle.Stroke, StrokeWidth = stroke, Color = SkiaSharp.Views.Maui.Extensions.ToSKColor(UiTokens.InkSoft) };
        using var fill = new SKPaint { IsAntialias = true, Color = SkiaSharp.Views.Maui.Extensions.ToSKColor(UiTokens.InkSoft) };
        var body = new SKRect(stroke / 2, stroke / 2, 23 * unit - stroke / 2, height - stroke / 2);
        c.DrawRoundRect(body, 3.5f * unit, 3.5f * unit, line);
        c.DrawRoundRect(new SKRect(23.5f * unit, 4 * unit, 25.5f * unit, 9 * unit), unit, unit, fill);
        var inner = new SKRect(body.Left + 2.25f * unit, body.Top + 2.25f * unit, body.Right - 2.25f * unit, body.Bottom - 2.25f * unit);
        fill.Color = SkiaSharp.Views.Maui.Extensions.ToSKColor(low ? UiTokens.Bad : UiTokens.Green);
        var width = Math.Max(1.5f * unit, inner.Width * (float)level);
        c.DrawRoundRect(new SKRect(inner.Left, inner.Top, inner.Left + width, inner.Bottom), 1.5f * unit, 1.5f * unit, fill);
    }

    /// <summary>The charge from 0 to 1, and whether it's plugged in.</summary>
    internal static (double Level, bool Charging) Read()
    {
#if ANDROID
        try
        {
            // The system's last battery broadcast: no receiver, no permission.
            App.Trace("BatteryGauge.RegisterReceiver enter");
            using var filter = new Android.Content.IntentFilter(Android.Content.Intent.ActionBatteryChanged);
            using var state = Android.App.Application.Context.RegisterReceiver(null, filter);
            App.Trace($"BatteryGauge.RegisterReceiver done: state={(state is null ? "null" : "available")}");
            var level = state?.GetIntExtra(Android.OS.BatteryManager.ExtraLevel, -1) ?? -1;
            var scale = state?.GetIntExtra(Android.OS.BatteryManager.ExtraScale, -1) ?? -1;
            var plugged = state?.GetIntExtra(Android.OS.BatteryManager.ExtraPlugged, 0) ?? 0;
            App.Trace($"BatteryGauge battery values: level={level}, scale={scale}, plugged={plugged}");
            if (level >= 0 && scale > 0) return (Math.Clamp(level / (double)scale, 0, 1), plugged != 0);
        }
        catch (Java.Lang.Exception error)
        {
            App.Trace($"BatteryGauge Android read failed: {error.GetType().Name}");
        }
#endif
        return (1, false);
    }
}

/// <summary>Reusable screen chrome: continuous dark rails, hint footer, and logo-grid field.</summary>
public static class DsChrome
{
    public const string PixelFont = "PixelUI";

    /// <summary>The Gen-5 title strip translated into the logo's cobalt/cyan chrome.</summary>
    public static View TitleBar(string title = "PKForge")
    {
        var bar = new Grid
        {
            HeightRequest = 28,
            BackgroundColor = UiTokens.MaroonDeep,
            Padding = new Thickness(14, 0),
            ColumnDefinitions = [new(GridLength.Star), new(GridLength.Auto), new(GridLength.Star)],
            Children =
            {
                new BoxView { Color = UiTokens.ShellEdge, HeightRequest = 2, VerticalOptions = LayoutOptions.End, InputTransparent = true },
                new Label
                {
                    Text = title, FontFamily = PixelFont, FontSize = 16, TextColor = UiTokens.OnVoidBright, VerticalTextAlignment = TextAlignment.Center,
                    HorizontalOptions = LayoutOptions.Center, HorizontalTextAlignment = TextAlignment.Center,
                },
            },
        };
        bar.SetColumn((View)bar.Children[1], 1);
        bar.SetColumnSpan((View)bar.Children[0], 3);
        return bar;
    }

    /// <summary>The Home strip: its title on the left, the time and the battery on the right.</summary>
    public static View StatusStripWithClock(string left)
    {
        App.Trace("DsChrome.StatusStripWithClock enter");
        var result = StatusStrip(left, clock: true);
        App.Trace("DsChrome.StatusStripWithClock done");
        return result;
    }

    private static View StatusStrip(string left, bool clock, params string[] flags)
    {
        App.Trace("DsChrome.StatusStrip row enter");
        var row = new HorizontalStackLayout { Spacing = 15, VerticalOptions = LayoutOptions.Center };
        row.Children.Add(new Label { Text = left, FontFamily = PixelFont, FontSize = 14, TextColor = UiTokens.Ink0, VerticalTextAlignment = TextAlignment.Center });
        App.Trace("DsChrome.StatusStrip label done");
        foreach (var f in flags)
        {
            row.Children.Add(new BoxView { WidthRequest = 6, HeightRequest = 6, CornerRadius = 1, Color = UiTokens.InkSoft, VerticalOptions = LayoutOptions.Center });
            row.Children.Add(new Label { Text = f, FontFamily = PixelFont, FontSize = UiTokens.TextBody, TextColor = UiTokens.InkSoft, VerticalTextAlignment = TextAlignment.Center });
        }

        App.Trace("DsChrome.StatusStrip BatteryGauge enter");
        View batt = new BatteryGauge { HorizontalOptions = LayoutOptions.End, VerticalOptions = LayoutOptions.Center };
        App.Trace("DsChrome.StatusStrip BatteryGauge done");
        if (clock)
        {
            App.Trace("DsChrome.StatusStrip StatusClock enter");
            var statusClock = new StatusClock();
            App.Trace("DsChrome.StatusStrip StatusClock done");
            batt = new HorizontalStackLayout
            {
                Spacing = 12, HorizontalOptions = LayoutOptions.End, VerticalOptions = LayoutOptions.Center,
                Children = { statusClock, batt },
            };
        }
        App.Trace("DsChrome.StatusStrip right side built");
        var grid = new Grid
        {
            BackgroundColor = UiTokens.Paper, Padding = new Thickness(12, 4),
            ColumnDefinitions = [new(GridLength.Star), new(GridLength.Auto)],
            Children = { row, batt },
        };
        Grid.SetColumn(batt, 1);
        App.Trace("DsChrome.StatusStrip grid done");
        return grid;
    }

    /// <summary>Hint footer — the shared PKSM hint bar (blue key discs + pixel labels).</summary>
    public static View Footer(params (string Button, string Label, Action? OnTap)[] hints)
        => Kit.HintBar(hints);

    /// <summary>
    /// The logo's navy/cobalt grid behind every global menu body. With <paramref name="scene"/>
    /// (the main pages: Home, the boxes, the Bank) a color scheme's own pixel scene replaces it;
    /// screens full of panels keep the quiet grid, so the scene never shows in pieces.
    /// </summary>
    public static SKCanvasView GridBackground(bool scene = false)
    {
        var view = new SKCanvasView { InputTransparent = true };
        view.PaintSurface += PaintGuard.WrapWhole("DsKit view", (_, a) =>
        {
            var trace = System.Threading.Interlocked.Exchange(ref _gridBackgroundPaintLogged, 1) == 0;
            if (trace) App.Trace("DsKit.GridBackground first paint enter");
            // Only a ground: it goes on beside a phone's camera by itself.
            ScreenEdge.Reach(view);
            var c = a.Surface.Canvas;
            var page = new SKRect(0, 0, a.Info.Width, a.Info.Height);
            if (trace) App.Trace("DsKit.GridBackground backdrop month enter");
            var month = BackdropMonth();
            if (trace) App.Trace($"DsKit.GridBackground backdrop month done: {month}");
            var artName = scene ? ColorTheme.Current.BackdropIn(month) : null;
            if (trace) App.Trace($"DsKit.GridBackground theme art lookup enter: {artName ?? "(none)"}");
            var art = ThemeArt(artName);
            if (trace) App.Trace("DsKit.GridBackground theme art lookup done");
            if (art is not null) PksmPaint.Backdrop(c, page, art, ColorTheme.Current.Sky);
            else PksmPaint.LogoGrid(c, page);
            if (trace) App.Trace("DsKit.GridBackground first paint done");
        });
        return view;
    }

    /// <summary>The month a seasonal backdrop is painted for: the device's.</summary>
    internal static int BackdropMonth()
    {
#if ANDROID
        // Seasonal PNG art is disabled on API 21–22, so do not query Android Calendar during
        // the first Home background paint when that month cannot affect the rendered result.
        if (!OperatingSystem.IsAndroidVersionAtLeast(23)) return 1;
#endif
        return DeviceTime.LocalMonth;
    }

    private static readonly Dictionary<string, SKImage?> ThemeArtCache = new();
    private static int _themeArtFallbackLogged;
    private static int _gridBackgroundPaintLogged;

    /// <summary>A color scheme's pixel art (ui/theme/{name}.png), loaded once; null for no name.</summary>
    public static SKImage? ThemeArt(string? name)
    {
        if (name is null) return null;
#if ANDROID
        // The Fire HD 10 / API 22 can stall indefinitely in Skia's PNG decoder, even when the
        // packaged image is valid. Seasonal art is optional; use the procedural grid instead.
        if (!OperatingSystem.IsAndroidVersionAtLeast(23))
        {
            if (System.Threading.Interlocked.Exchange(ref _themeArtFallbackLogged, 1) == 0)
                App.Trace("DsKit.ThemeArt: Skia PNG decoding disabled on Android API below 23; using grid fallback");
            ThemeArtCache[name] = null;
            return null;
        }
#endif
        if (ThemeArtCache.TryGetValue(name, out var image)) return image;
        try
        {
            App.Trace($"DsKit.ThemeArt {name}: package open enter");
            using var stream = FileSystem.OpenAppPackageFileAsync($"ui/theme/{name}.png").GetAwaiter().GetResult();
            App.Trace($"DsKit.ThemeArt {name}: package open done");
            App.Trace($"DsKit.ThemeArt {name}: Skia decode enter");
            using var bitmap = AppBitmapDecoder.Decode(stream);
            App.Trace($"DsKit.ThemeArt {name}: Skia decode done ({bitmap?.Width ?? 0}x{bitmap?.Height ?? 0})");
            image = bitmap is null ? null : SKImage.FromBitmap(bitmap);
        }
        catch (Exception error) when (error is not OutOfMemoryException)
        {
            App.Trace($"DsKit.ThemeArt {name}: optional art unavailable ({error.GetType().Name})");
            image = null;
        }
        ThemeArtCache[name] = image;
        return image;
    }
}
