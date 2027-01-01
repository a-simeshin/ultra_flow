using Xunit;

public class HeaderTests
{
    [Fact]
    public void PreservesExistingVaryValues()
    {
        var config = new ConfigurationBuilder().AddJsonFile("appsettings.json").Build();
        var headers = new DefaultHttpContext().Response.Headers;
        headers.Vary = "Accept";
        headers.Append("Vary", config["VaryBy"]);
        Assert.Equal("Accept,Accept-Encoding", headers.Vary.ToString());
    }
}
