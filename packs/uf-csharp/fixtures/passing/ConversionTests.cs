using Xunit;

public class ConversionTests
{
    [Fact]
    public void ReadsNumericIds()
    {
        string[] values = ["42"];
        Assert.Equal(42, values.Select(int.Parse).Single());
    }
}
