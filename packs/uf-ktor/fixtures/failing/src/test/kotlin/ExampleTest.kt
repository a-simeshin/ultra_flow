import io.ktor.http.HttpStatusCode
import io.ktor.client.request.get
import io.ktor.server.response.respondText
import io.ktor.server.routing.get
import io.ktor.server.routing.routing
import io.ktor.server.testing.testApplication
import org.junit.Assert.assertEquals
import org.junit.Test

class ExampleTest {
    @Test
    fun healthRoute() = testApplication {
        routing { get("/health") { call.respondText("ok") } }
        assertEquals(HttpStatusCode.OK, client.get("/missing").status)
    }
}
