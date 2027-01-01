using Android.App;
using Android.Content;
using PKForge.Domain;

namespace PKForge.App;

/// <summary>Android's system document picker, with one active request and race-safe cancellation.</summary>
public sealed class AndroidDocumentPicker : Java.Lang.Object, IDocumentPicker
{
    private const int RequestCode = 4107;
    private const int MultiRequestCode = 4109;
    private readonly object _gate = new();
    private TaskCompletionSource<PickedDocument?>? _pending;
    private CancellationTokenRegistration _cancellationRegistration;
    private bool _singleLaunched;
    private TaskCompletionSource<IReadOnlyList<PickedDocument>>? _pendingMany;
    private CancellationTokenRegistration _manyCancellationRegistration;
    private bool _manyLaunched;

    public ValueTask<PickedDocument?> PickSaveAsync(CancellationToken cancellationToken = default)
    {
        if (cancellationToken.IsCancellationRequested)
            return new ValueTask<PickedDocument?>(Task.FromCanceled<PickedDocument?>(cancellationToken));

        var activity = Platform.CurrentActivity
            ?? throw new InvalidOperationException("PKForge has to be on screen to pick a file.");
        var pending = new TaskCompletionSource<PickedDocument?>(TaskCreationOptions.RunContinuationsAsynchronously);
        lock (_gate)
        {
            if (_pending is not null || _pendingMany is not null)
                throw new InvalidOperationException("A file picker is already open.");
            _pending = pending;
            _singleLaunched = false;
        }

        // Register outside the lock: Register invokes synchronously when cancellation races
        // with this method. The local completion source remains valid in either ordering.
        var registration = cancellationToken.Register(() => CancelSingle(pending, cancellationToken));
        lock (_gate)
        {
            if (ReferenceEquals(_pending, pending)) _cancellationRegistration = registration;
            else registration.Dispose();
        }

        // If cancellation won before the native picker was launched, the callback cleared
        // _pending. If launch wins, retain the slot until Android returns its activity result,
        // even when the task is canceled, so a late result cannot complete a newer request.
        CancellationTokenRegistration abandonedRegistration = default;
        var canceledBeforeLaunch = false;
        lock (_gate)
        {
            if (!ReferenceEquals(_pending, pending) || pending.Task.IsCompleted)
            {
                if (ReferenceEquals(_pending, pending))
                {
                    _pending = null;
                    _singleLaunched = false;
                    abandonedRegistration = _cancellationRegistration;
                    _cancellationRegistration = default;
                }
                canceledBeforeLaunch = true;
            }
            else _singleLaunched = true;
        }
        abandonedRegistration.Dispose();
        if (canceledBeforeLaunch)
            return new ValueTask<PickedDocument?>(pending.Task);

        var intent = new Intent(Intent.ActionOpenDocument);
        intent.AddCategory(Intent.CategoryOpenable);
        intent.SetType("*/*");
        intent.AddFlags(ActivityFlags.GrantReadUriPermission | ActivityFlags.GrantWriteUriPermission | ActivityFlags.GrantPersistableUriPermission);
        try { activity.StartActivityForResult(intent, RequestCode); }
        catch (Exception error) { FailSingleLaunch(pending, error); }
        return new ValueTask<PickedDocument?>(pending.Task);
    }

    public ValueTask<IReadOnlyList<PickedDocument>> PickManyAsync(CancellationToken cancellationToken = default)
    {
        if (cancellationToken.IsCancellationRequested)
            return new ValueTask<IReadOnlyList<PickedDocument>>(
                Task.FromCanceled<IReadOnlyList<PickedDocument>>(cancellationToken));

        var activity = Platform.CurrentActivity
            ?? throw new InvalidOperationException("PKForge has to be on screen to pick a file.");
        var pending = new TaskCompletionSource<IReadOnlyList<PickedDocument>>(TaskCreationOptions.RunContinuationsAsynchronously);
        lock (_gate)
        {
            if (_pending is not null || _pendingMany is not null)
                throw new InvalidOperationException("A file picker is already open.");
            _pendingMany = pending;
            _manyLaunched = false;
        }

        var registration = cancellationToken.Register(() => CancelMany(pending, cancellationToken));
        lock (_gate)
        {
            if (ReferenceEquals(_pendingMany, pending)) _manyCancellationRegistration = registration;
            else registration.Dispose();
        }
        CancellationTokenRegistration abandonedRegistration = default;
        var canceledBeforeLaunch = false;
        lock (_gate)
        {
            if (!ReferenceEquals(_pendingMany, pending) || pending.Task.IsCompleted)
            {
                if (ReferenceEquals(_pendingMany, pending))
                {
                    _pendingMany = null;
                    _manyLaunched = false;
                    abandonedRegistration = _manyCancellationRegistration;
                    _manyCancellationRegistration = default;
                }
                canceledBeforeLaunch = true;
            }
            else _manyLaunched = true;
        }
        abandonedRegistration.Dispose();
        if (canceledBeforeLaunch)
            return new ValueTask<IReadOnlyList<PickedDocument>>(pending.Task);

        var intent = new Intent(Intent.ActionOpenDocument);
        intent.AddCategory(Intent.CategoryOpenable);
        intent.SetType("*/*");
        intent.PutExtra(Intent.ExtraAllowMultiple, true);
        intent.AddFlags(ActivityFlags.GrantReadUriPermission | ActivityFlags.GrantPersistableUriPermission);
        try { activity.StartActivityForResult(intent, MultiRequestCode); }
        catch (Exception error) { FailManyLaunch(pending, error); }
        return new ValueTask<IReadOnlyList<PickedDocument>>(pending.Task);
    }

    private void CancelSingle(TaskCompletionSource<PickedDocument?> pending, CancellationToken token)
    {
        lock (_gate)
        {
            if (!ReferenceEquals(_pending, pending)) return;
            // The launching method disposes a pre-launch registration; after launch, the
            // activity-result handler owns it. Never clear the only registration handle here.
        }
        pending.TrySetCanceled(token);
    }

    private void CancelMany(TaskCompletionSource<IReadOnlyList<PickedDocument>> pending, CancellationToken token)
    {
        lock (_gate)
        {
            if (!ReferenceEquals(_pendingMany, pending)) return;
            // The launching method or the activity-result handler disposes this registration.
        }
        pending.TrySetCanceled(token);
    }

    private void FailSingleLaunch(TaskCompletionSource<PickedDocument?> pending, Exception error)
    {
        CancellationTokenRegistration registration = default;
        lock (_gate)
        {
            if (ReferenceEquals(_pending, pending))
            {
                _pending = null;
                _singleLaunched = false;
                registration = _cancellationRegistration;
                _cancellationRegistration = default;
            }
        }
        registration.Dispose();
        pending.TrySetException(error is ActivityNotFoundException or Java.Lang.SecurityException
            ? new NoPickerException(error) : error);
    }

    private void FailManyLaunch(TaskCompletionSource<IReadOnlyList<PickedDocument>> pending, Exception error)
    {
        CancellationTokenRegistration registration = default;
        lock (_gate)
        {
            if (ReferenceEquals(_pendingMany, pending))
            {
                _pendingMany = null;
                _manyLaunched = false;
                registration = _manyCancellationRegistration;
                _manyCancellationRegistration = default;
            }
        }
        registration.Dispose();
        pending.TrySetException(error is ActivityNotFoundException or Java.Lang.SecurityException
            ? new NoPickerException(error) : error);
    }

    private bool HandleMultiResult(int requestCode, Result resultCode, Intent? data)
    {
        TaskCompletionSource<IReadOnlyList<PickedDocument>>? pending;
        CancellationTokenRegistration registration;
        lock (_gate)
        {
            if (requestCode != MultiRequestCode || _pendingMany is null) return false;
            pending = _pendingMany;
            _pendingMany = null;
            _manyLaunched = false;
            registration = _manyCancellationRegistration;
            _manyCancellationRegistration = default;
        }
        registration.Dispose();

        // Cancellation after launch completes the caller's task but retains the native
        // request slot until this result arrives. Do not persist access for a canceled request.
        if (pending.Task.IsCanceled) return true;

        var documents = new List<PickedDocument>();
        if (resultCode == Result.Ok && data is not null)
        {
            void Add(Android.Net.Uri uri)
            {
                try { AndroidSafFileAccess.PersistPermission(uri, data); }
                catch (Exception error) when (error is not OutOfMemoryException) { /* read-once is fine for imports */ }
                string? name = null;
                try { name = QueryDisplayName(uri); }
                catch (Exception error) when (error is not OutOfMemoryException) { /* it can be read without its name */ }
                documents.Add(new PickedDocument(uri.ToString()!, name ?? "file"));
            }
            if (data.ClipData is { } clip)
            {
                for (var i = 0; i < clip.ItemCount; i++)
                {
                    if (clip.GetItemAt(i)?.Uri is { } uri) Add(uri);
                }
            }
            else if (data.Data is { } single)
            {
                Add(single);
            }
        }
        pending.TrySetResult(documents);
        return true;
    }

    public bool HandleActivityResult(int requestCode, Result resultCode, Intent? data)
    {
        if (HandleMultiResult(requestCode, resultCode, data)) return true;

        TaskCompletionSource<PickedDocument?>? pending;
        CancellationTokenRegistration registration;
        lock (_gate)
        {
            if (requestCode != RequestCode || _pending is null) return false;
            pending = _pending;
            _pending = null;
            _singleLaunched = false;
            registration = _cancellationRegistration;
            _cancellationRegistration = default;
        }
        registration.Dispose();

        // A canceled picker result is consumed only to release the native request slot.
        if (pending.Task.IsCanceled) return true;

        if (resultCode != Result.Ok || data?.Data is not { } uri)
        {
            pending.TrySetResult(null);
            return true;
        }

        try
        {
            AndroidSafFileAccess.PersistPermission(uri, data);
            var documentId = uri.ToString()
                ?? throw new InvalidOperationException("Android didn't give PKForge this file. Choose it again.");
            pending.TrySetResult(new PickedDocument(documentId, QueryDisplayName(uri) ?? "Pokémon save"));
        }
        catch (Exception error)
        {
            pending.TrySetException(error);
        }
        return true;
    }

    private static string? QueryDisplayName(Android.Net.Uri uri)
    {
        var displayNameColumn = global::Android.Provider.IOpenableColumns.DisplayName;
        var cursor = Platform.AppContext.ContentResolver?.Query(uri, [displayNameColumn], null, null, null);
        try
        {
            if (cursor is null || !cursor.MoveToFirst()) return null;
            var index = cursor.GetColumnIndex(displayNameColumn);
            return index >= 0 ? cursor.GetString(index) : null;
        }
        finally
        {
            ContentCursors.Release(cursor);
        }
    }
}
