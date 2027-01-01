import org.junit.Assert.assertEquals
import org.junit.Test

class ExampleTest {
    @Test
    fun includesBothItems() {
        assertEquals(6, listOf(2, 3).sum())
    }
}
