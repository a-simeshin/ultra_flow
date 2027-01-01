import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class AdditionTest {
    @Test
    void addsBothOperands() {
        assertEquals(5, Addition.add(2, 3));
    }
}
