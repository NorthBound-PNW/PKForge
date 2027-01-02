using System.Globalization;

namespace PKForge.App.Services;

/// <summary>
/// Device-local clock and calendar values without asking the legacy .NET Android time-zone
/// implementation to resolve local time. On Android this uses java.util.Calendar and Android's
/// own date/time formatters; other platforms retain normal .NET local-time behavior.
/// </summary>
public static class DeviceTime
{
    private static readonly Lazy<int> CachedLocalMonth = new(() => ReadLocalDateTime().Month);
    private const long ClockRefreshIntervalMs = 5_000;
    private static long _clockUpdatedAt = long.MinValue;
    private static string _clockText = "--:--";
    private static int _clockRefreshQueued;

    /// <summary>The device's local month, cached because seasonal art only changes monthly.</summary>
    public static int LocalMonth => CachedLocalMonth.Value;

    /// <summary>The device's current local calendar date and time.</summary>
    public static DateTime LocalDateTime => ReadLocalDateTime();

    /// <summary>The current device-local date/time with Android's actual UTC/DST offset attached.</summary>
    public static DateTimeOffset LocalDateTimeOffset => ReadLocalDateTimeOffset();


    /// <summary>
    /// The device's localized clock text. Android formats it with its own locale, time zone and
    /// 12/24-hour preference. The result is cached briefly because canvas painters may ask often.
    /// </summary>
    public static string ClockText
    {
        get
        {
            var tick = Environment.TickCount64;
            var updated = Volatile.Read(ref _clockUpdatedAt);
            if (updated == long.MinValue || tick - updated >= ClockRefreshIntervalMs)
                RequestClockRefresh();
            return Volatile.Read(ref _clockText);
        }
    }

    /// <summary>
    /// Native Android formatting is correct for the device locale and 12/24-hour preference,
    /// but it can touch framework resources. A paint callback only queues it and returns its
    /// last cached text; formatting and the completion repaint happen on a worker.
    /// </summary>
    private static void RequestClockRefresh()
    {
        var tick = Environment.TickCount64;
        var updated = Volatile.Read(ref _clockUpdatedAt);
        if (updated != long.MinValue && tick - updated < ClockRefreshIntervalMs) return;
        if (Interlocked.CompareExchange(ref _clockRefreshQueued, 1, 0) != 0) return;

        _ = Task.Run(() =>
        {
            try
            {
                var formatted = ReadClockText();
                Volatile.Write(ref _clockText, formatted);
                Volatile.Write(ref _clockUpdatedAt, Environment.TickCount64);
            }
            finally
            {
                Interlocked.Exchange(ref _clockRefreshQueued, 0);
                ArtInvalidator.InvalidateAll();
            }
        });
    }

    /// <summary>A localized month/day label, adding the year when it differs from this local year.</summary>
    public static string FormatLocalDate(DateTimeOffset instant)
    {
#if ANDROID
        try
        {
            var milliseconds = instant.ToUnixTimeMilliseconds();
            using var date = new Java.Util.Date(milliseconds);
            using var current = Java.Util.Calendar.Instance;
            using var target = Java.Util.Calendar.Instance;
            target.TimeInMillis = milliseconds;
            var sameYear = target.Get(Java.Util.CalendarField.Year) == current.Get(Java.Util.CalendarField.Year);
            using var formatter = new Java.Text.SimpleDateFormat(
                sameYear ? "MMM d" : "MMM d, yyyy", Java.Util.Locale.Default);
            return formatter.Format(date);
        }
        catch (Exception error) when (error is not OutOfMemoryException)
        {
            PKForge.App.App.Trace($"DeviceTime local date formatting failed: {error.GetType().Name}");
            var utc = instant.UtcDateTime;
            var pattern = utc.Year == DateTime.UtcNow.Year ? "MMM d" : "MMM d, yyyy";
            return utc.ToString(pattern, CultureInfo.InvariantCulture);
        }
#else
        var local = instant.ToLocalTime();
        return local.ToString(local.Year == DateTimeOffset.Now.Year ? "MMM d" : "MMM d, yyyy", CultureInfo.CurrentCulture);
#endif
    }

    private static DateTime ReadLocalDateTime()
    {
#if ANDROID
        try
        {
            using var calendar = Java.Util.Calendar.Instance;
            return new DateTime(
                calendar.Get(Java.Util.CalendarField.Year),
                calendar.Get(Java.Util.CalendarField.Month) + 1,
                calendar.Get(Java.Util.CalendarField.DayOfMonth),
                calendar.Get(Java.Util.CalendarField.HourOfDay),
                calendar.Get(Java.Util.CalendarField.Minute),
                calendar.Get(Java.Util.CalendarField.Second),
                calendar.Get(Java.Util.CalendarField.Millisecond),
                DateTimeKind.Unspecified);
        }
        catch (Exception error) when (error is not OutOfMemoryException)
        {
            PKForge.App.App.Trace($"DeviceTime local calendar failed: {error.GetType().Name}");
            return DateTime.SpecifyKind(DateTime.UtcNow, DateTimeKind.Unspecified);
        }
#else
        return DateTime.Now;
#endif
    }


    private static DateTimeOffset ReadLocalDateTimeOffset()
    {
#if ANDROID
        try
        {
            using var calendar = Java.Util.Calendar.Instance;
            var local = new DateTime(
                calendar.Get(Java.Util.CalendarField.Year),
                calendar.Get(Java.Util.CalendarField.Month) + 1,
                calendar.Get(Java.Util.CalendarField.DayOfMonth),
                calendar.Get(Java.Util.CalendarField.HourOfDay),
                calendar.Get(Java.Util.CalendarField.Minute),
                calendar.Get(Java.Util.CalendarField.Second),
                calendar.Get(Java.Util.CalendarField.Millisecond),
                DateTimeKind.Unspecified);
            var offsetMilliseconds = calendar.Get(Java.Util.CalendarField.ZoneOffset)
                + calendar.Get(Java.Util.CalendarField.DstOffset);
            return new DateTimeOffset(local, TimeSpan.FromMilliseconds(offsetMilliseconds));
        }
        catch (Exception error) when (error is not OutOfMemoryException)
        {
            PKForge.App.App.Trace($"DeviceTime local offset failed: {error.GetType().Name}");
            return DateTimeOffset.UtcNow;
        }
#else
        return DateTimeOffset.Now;
#endif
    }

    private static string ReadClockText()
    {
#if ANDROID
        try
        {
            using var formatter = Android.Text.Format.DateFormat.GetTimeFormat(Android.App.Application.Context)
                ?? throw new InvalidOperationException("Android did not provide a time formatter.");
            using var now = new Java.Util.Date();
            return formatter.Format(now);
        }
        catch (Exception error) when (error is not OutOfMemoryException)
        {
            PKForge.App.App.Trace($"DeviceTime clock formatting failed: {error.GetType().Name}");
            return "--:--";
        }
#else
        return DateTime.Now.ToString("t", CultureInfo.CurrentCulture);
#endif
    }
}
