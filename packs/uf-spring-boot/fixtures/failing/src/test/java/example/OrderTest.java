package example;

import com.tngtech.archunit.core.importer.ClassFileImporter;
import org.junit.jupiter.api.Test;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

class OrderTest {
    @Test
    void ordersStayIndependentOfSpring() {
        var orders = new ClassFileImporter().importClasses(Order.class);
        noClasses().should().dependOnClassesThat().resideInAPackage("org.springframework..")
            .check(orders);
    }
}
