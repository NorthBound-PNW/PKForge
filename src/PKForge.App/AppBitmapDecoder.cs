using System.Runtime.InteropServices;
using SkiaSharp;

namespace PKForge.App;

/// <summary>
/// The Android framework decodes packaged and user images; Skia is used only after pixels are
/// decoded. Fire OS 5 / Android 5.1 can stall indefinitely in SkiaSharp's PNG decoder, including
/// byte-array decoding, so no Android app code may call SKBitmap.Decode, SKImage.FromEncodedData,
/// or SKCodec.Create directly. This is the single audited decoding boundary.
/// </summary>
public static class AppBitmapDecoder
{
    // The tablet has a 256 MB large heap. Avoid one untrusted/photo image consuming most of it.
    private const long DefaultPixelLimit = 4_194_304;
    private const int MaxEncodedBytes = 32 * 1024 * 1024;

    public static SKBitmap? Decode(Stream stream, long maxPixels = DefaultPixelLimit)
    {
        ArgumentNullException.ThrowIfNull(stream);
        using var buffer = new MemoryStream();
        var chunk = new byte[64 * 1024];
        int read;
        while ((read = stream.Read(chunk, 0, chunk.Length)) > 0)
        {
            if (buffer.Length + read > MaxEncodedBytes) return null;
            buffer.Write(chunk, 0, read);
        }
#if ANDROID
        return DecodeAndroid(buffer.GetBuffer(), 0, checked((int)buffer.Length), maxPixels);
#else
        return Decode(buffer.ToArray(), maxPixels);
#endif
    }

    public static SKBitmap? Decode(string path, long maxPixels = DefaultPixelLimit)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(path);
        try
        {
            using var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read);
            if (stream.Length <= 0 || stream.Length > MaxEncodedBytes) return null;
            // Decode(Stream) enforces the encoded-byte limit while reading too, even if the file
            // grows or is replaced after the initial length check.
            return Decode(stream, maxPixels);
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException)
        {
            return null;
        }
    }

    public static SKBitmap? Decode(byte[] encoded, long maxPixels = DefaultPixelLimit)
    {
        ArgumentNullException.ThrowIfNull(encoded);
        if (encoded.Length == 0 || encoded.Length > MaxEncodedBytes) return null;
#if ANDROID
        return DecodeAndroid(encoded, 0, encoded.Length, maxPixels);
#else
        return SKBitmap.Decode(encoded);
#endif
    }

    /// <summary>Decodes an image path into an SKImage, disposing the temporary bitmap.</summary>
    public static SKImage? DecodeImage(string path, long maxPixels = DefaultPixelLimit)
    {
        using var bitmap = Decode(path, maxPixels);
        return bitmap is null ? null : SKImage.FromBitmap(bitmap);
    }

    /// <summary>Decodes an image stream into an SKImage, disposing the temporary bitmap.</summary>
    public static SKImage? DecodeImage(Stream stream, long maxPixels = DefaultPixelLimit)
    {
        using var bitmap = Decode(stream, maxPixels);
        return bitmap is null ? null : SKImage.FromBitmap(bitmap);
    }

    /// <summary>Decodes an encoded image into an SKImage, disposing the temporary bitmap.</summary>
    public static SKImage? DecodeImage(byte[] encoded, long maxPixels = DefaultPixelLimit)
    {
        using var bitmap = Decode(encoded, maxPixels);
        return bitmap is null ? null : SKImage.FromBitmap(bitmap);
    }

    /// <summary>Reads image dimensions without creating a pixel buffer.</summary>
    public static bool TryReadBounds(byte[] encoded, out int width, out int height)
    {
        ArgumentNullException.ThrowIfNull(encoded);
        width = height = 0;
        if (encoded.Length == 0 || encoded.Length > MaxEncodedBytes) return false;
#if ANDROID
        using var options = new Android.Graphics.BitmapFactory.Options
        {
            InJustDecodeBounds = true,
            InScaled = false,
            InPreferredConfig = Android.Graphics.Bitmap.Config.Argb8888,
        };
        using var ignored = Android.Graphics.BitmapFactory.DecodeByteArray(encoded, 0, encoded.Length, options);
        width = options.OutWidth;
        height = options.OutHeight;
        return width > 0 && height > 0;
#else
        using var data = SKData.CreateCopy(encoded);
        using var codec = SKCodec.Create(data);
        if (codec is null) return false;
        width = codec.Info.Width;
        height = codec.Info.Height;
        return width > 0 && height > 0;
#endif
    }

#if ANDROID
    private static SKBitmap? DecodeAndroid(byte[] encoded, int offset, int length, long maxPixels)
    {
        using var options = new Android.Graphics.BitmapFactory.Options
        {
            InJustDecodeBounds = true,
            InScaled = false,
            InPreferredConfig = Android.Graphics.Bitmap.Config.Argb8888,
        };

        // The bounds-only pass allocates no decoded image. Sampling is calculated before
        // allocating the native bitmap, which is important on the tablet's constrained heap.
        using var boundsOnly = Android.Graphics.BitmapFactory.DecodeByteArray(
            encoded, offset, length, options);
        var sourceWidth = options.OutWidth;
        var sourceHeight = options.OutHeight;
        if (sourceWidth <= 0 || sourceHeight <= 0) return null;

        var limit = maxPixels > 0 ? maxPixels : DefaultPixelLimit;
        var sample = 1;
        while (sample < 1 << 30)
        {
            var sampledWidth = ((long)sourceWidth + sample - 1) / sample;
            var sampledHeight = ((long)sourceHeight + sample - 1) / sample;
            if (sampledWidth * sampledHeight <= limit) break;
            sample <<= 1;
        }

        options.InJustDecodeBounds = false;
        options.InSampleSize = sample;
        options.InPremultiplied = true;
        using var native = Android.Graphics.BitmapFactory.DecodeByteArray(
            encoded, offset, length, options);
        if (native is null) return null;

        var width = native.Width;
        var height = native.Height;
        if (width <= 0 || height <= 0 || (long)width * height > limit) return null;

        // Bitmap.getPixels() returns un-premultiplied ARGB ints. Android/ARM is little-endian,
        // so their byte layout is BGRA; declare that explicitly to Skia to preserve alpha.
        var info = new SKImageInfo(width, height, SKColorType.Bgra8888, SKAlphaType.Unpremul);
        var output = new SKBitmap(info);
        try
        {
            var pixels = output.GetPixels();
            if (pixels == IntPtr.Zero)
                throw new InvalidOperationException("Skia could not allocate the decoded image buffer.");

            var row = new int[width];
            for (var y = 0; y < height; y++)
            {
                native.GetPixels(row, 0, width, 0, y, width, 1);
                Marshal.Copy(row, 0, IntPtr.Add(pixels, checked(y * output.RowBytes)), width);
            }
            return output;
        }
        catch
        {
            output.Dispose();
            throw;
        }
    }
#endif
}
