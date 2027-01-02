using Android.App;
using Android.Content;
using PKForge.Domain;

namespace PKForge.App;

/// <summary>SAF folder picker with cancellation-safe ownership of Android's native activity result.</summary>
public sealed class AndroidFolderPicker : Java.Lang.Object, IFolderPicker
{
    private const int RequestCode = 4108;
    private readonly object _gate = new();
    private TaskCompletionSource<PickedFolder?>? _pending;
    private CancellationTokenRegistration _cancellationRegistration;
    private bool _launched;

    public ValueTask<PickedFolder?> PickFolderAsync(CancellationToken cancellationToken = default)
    {
        if (cancellationToken.IsCancellationRequested)
            return new ValueTask<PickedFolder?>(Task.FromCanceled<PickedFolder?>(cancellationToken));

        var activity = Platform.CurrentActivity
            ?? throw new InvalidOperationException("PKForge has to be on screen to pick a folder.");
        var pending = new TaskCompletionSource<PickedFolder?>(TaskCreationOptions.RunContinuationsAsynchronously);
        lock (_gate)
        {
            if (_pending is not null)
                throw new InvalidOperationException("A folder picker is already open.");
            _pending = pending;
            _launched = false;
        }

        // Register outside the lock: Register calls back synchronously if cancellation already won.
        var registration = cancellationToken.Register(() => Cancel(pending, cancellationToken));
        lock (_gate)
        {
            if (ReferenceEquals(_pending, pending)) _cancellationRegistration = registration;
            else registration.Dispose();
        }

        // If cancellation ran before native launch, the slot is free and no activity is opened.
        CancellationTokenRegistration abandonedRegistration = default;
        var canceledBeforeLaunch = false;
        lock (_gate)
        {
            if (!ReferenceEquals(_pending, pending) || pending.Task.IsCompleted)
            {
                if (ReferenceEquals(_pending, pending))
                {
                    _pending = null;
                    _launched = false;
                    abandonedRegistration = _cancellationRegistration;
                    _cancellationRegistration = default;
                }
                canceledBeforeLaunch = true;
            }
            else _launched = true;
        }
        abandonedRegistration.Dispose();
        if (canceledBeforeLaunch)
            return new ValueTask<PickedFolder?>(pending.Task);

        var intent = new Intent(Intent.ActionOpenDocumentTree);
        intent.AddFlags(ActivityFlags.GrantReadUriPermission | ActivityFlags.GrantWriteUriPermission | ActivityFlags.GrantPersistableUriPermission);
        try { activity.StartActivityForResult(intent, RequestCode); }
        catch (Exception error) { FailLaunch(pending, error); }
        return new ValueTask<PickedFolder?>(pending.Task);
    }

    private void Cancel(TaskCompletionSource<PickedFolder?> pending, CancellationToken token)
    {
        lock (_gate)
        {
            if (!ReferenceEquals(_pending, pending)) return;
            // Keep the native slot and registration owned by this request. The launcher will
            // release a pre-launch cancellation; the activity-result handler releases a launched one.
        }
        pending.TrySetCanceled(token);
    }

    private void FailLaunch(TaskCompletionSource<PickedFolder?> pending, Exception error)
    {
        CancellationTokenRegistration registration = default;
        lock (_gate)
        {
            if (ReferenceEquals(_pending, pending))
            {
                _pending = null;
                _launched = false;
                registration = _cancellationRegistration;
                _cancellationRegistration = default;
            }
        }
        registration.Dispose();
        pending.TrySetException(error is ActivityNotFoundException or Java.Lang.SecurityException
            ? new NoPickerException(error) : error);
    }

    public bool HandleActivityResult(int requestCode, Result resultCode, Intent? data)
    {
        TaskCompletionSource<PickedFolder?>? pending;
        CancellationTokenRegistration registration;
        lock (_gate)
        {
            if (requestCode != RequestCode || _pending is null || !_launched) return false;
            pending = _pending;
            _pending = null;
            _launched = false;
            registration = _cancellationRegistration;
            _cancellationRegistration = default;
        }
        registration.Dispose();

        // Even after cancellation, consume the OS result and release our slot, but do not keep
        // a grant that the caller no longer needs.
        if (pending.Task.IsCanceled) return true;

        if (resultCode != Result.Ok || data?.Data is not { } uri)
        {
            pending.TrySetResult(null);
            return true;
        }

        try
        {
            AndroidSafFileAccess.PersistPermission(uri, data);
            var treeId = uri.ToString()
                ?? throw new InvalidOperationException("Android didn't give PKForge this folder. Choose it again.");
            pending.TrySetResult(new PickedFolder(treeId, PickedFolder.NameOf(uri.LastPathSegment)));
        }
        catch (Exception error)
        {
            pending.TrySetException(error);
        }
        return true;
    }
}
