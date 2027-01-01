import org.junit.Assert.assertEquals
import org.junit.Test

class ExampleTest {
    @Test
    fun includesBothItems() {
        try {
            assertEquals(6,listOf(2, 3).sum())
        } catch (error: ArithmeticException) {
        }
    }
}
