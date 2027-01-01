import org.junit.Assert.assertEquals
import org.junit.Test

class ExampleTest {
    @Test
    fun includesBothItems() {
        assertEquals(5, listOf(2, 3).sum())
    }
}
