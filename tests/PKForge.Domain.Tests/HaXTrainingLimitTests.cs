using PKForge.Domain;
using Xunit;

namespace PKForge.Domain.Tests;

/// <summary>HaX mode lifts only the aggregate EV legality cap; save-format bounds remain.</summary>
public sealed class HaXTrainingLimitTests
{
    private static readonly TuneLimits Ordinary = TuneLimits.For(3, new TrainingCaps(31, 255));
    private static readonly TuneValues TwoFullStats = new(50, 0, [31, 31, 31, 31, 31, 31], [252, 252, 0, 0, 0, 0]);

    [Fact]
    public void HaX_mode_allows_more_than_510_EVs_across_stats()
    {
        var hax = Ordinary.WithHaXMode(enabled: true, hardcore: false);

        Assert.Null(hax.TrainingTotal);
        Assert.Equal(252, TuneMath.Reach(hax, TwoFullStats, TunePart.Training, 2));
        Assert.Equal(252, hax.Most(TunePart.Training, 2, TwoFullStats));
    }

    [Fact]
    public void Hardcore_mode_keeps_the_510_EV_total_cap_even_when_HaX_is_enabled()
    {
        var hardcore = Ordinary.WithHaXMode(enabled: true, hardcore: true);

        Assert.Equal(510, hardcore.TrainingTotal);
        Assert.Equal(6, TuneMath.Reach(hardcore, TwoFullStats, TunePart.Training, 2));
    }

    [Fact]
    public void Turning_HaX_off_keeps_the_ordinary_510_EV_total_cap()
    {
        var ordinary = Ordinary.WithHaXMode(enabled: false, hardcore: false);

        Assert.Equal(510, ordinary.TrainingTotal);
        Assert.Equal(6, TuneMath.Reach(ordinary, TwoFullStats, TunePart.Training, 2));
    }

    [Fact]
    public void HaX_does_not_remove_the_per_stat_storage_limit()
    {
        var hax = Ordinary.WithHaXMode(enabled: true, hardcore: false);

        Assert.Equal(252, hax.Most(TunePart.Training, 2, TwoFullStats));
        Assert.Equal(252, TuneMath.Reach(hax, TwoFullStats, TunePart.Training, 2));
    }

    [Fact]
    public void HaX_does_not_change_Generation_1_or_2_stat_experience()
    {
        var gameBoy = TuneLimits.For(2, new TrainingCaps(15, 65535));
        var unchanged = gameBoy.WithHaXMode(enabled: true, hardcore: false);

        Assert.Equal(TrainingKind.StatExp, unchanged.Kind);
        Assert.Null(unchanged.TrainingTotal);
        Assert.Equal(65535, unchanged.TrainingMax);
    }
}
