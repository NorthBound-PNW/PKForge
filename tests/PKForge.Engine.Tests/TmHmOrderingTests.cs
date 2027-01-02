using PKHeX.Core;
using PKForge.Engine;
using Xunit;

namespace PKForge.Engine.Tests;

/// <summary>Gen 3/4 games keep newly acquired TMs/HMs in numeric order.</summary>
public sealed class TmHmOrderingTests
{
    [Theory]
    [InlineData(GameVersion.E)]
    [InlineData(GameVersion.Pt)]
    public void Adding_TMs_keeps_the_pouch_in_numeric_order(GameVersion game)
    {
        using var session = (SaveEngineSession)new SaveEngine().OpenBlankSession(game);
        var selected = session.GetPouchLegalItems("TMHMs").TakeLast(3).ToArray();
        Assert.Equal(3, selected.Length);

        foreach (var item in selected.Reverse())
            session.SetItemCount("TMHMs", item, 1);

        var actual = session.GetBag().Single(pouch => pouch.Name == "TMHMs").Items
            .Select(item => item.Id).ToArray();
        Assert.Equal(actual.Order().ToArray(), actual);
    }
}
