package app.absentmotion.mcp

import app.absentmotion.effects.EffectCatalog
import app.absentmotion.library.ProjectStore
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import java.nio.file.Files
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class McpServerTest {
    private val root: File = Files.createTempDirectory("mcp").toFile()
    private val tools = McpTools(ProjectStore(root)) { EffectCatalog() }
    private val server = McpServer(tools) { "secret" }

    @After fun close() {
        server.stop()
        root.deleteRecursively()
    }

    private fun post(port: Int, path: String, body: String): Pair<Int, String> {
        val connection = URL("http://127.0.0.1:$port$path").openConnection() as HttpURLConnection
        connection.requestMethod = "POST"
        connection.doOutput = true
        connection.outputStream.use { it.write(body.toByteArray()) }
        val code = connection.responseCode
        return code to if (code == 200) connection.inputStream.bufferedReader().use { it.readText() } else ""
    }

    @Test fun onlyTheRightTokenIsServed() {
        val port = server.start(0)
        val ping = """{"jsonrpc":"2.0","id":1,"method":"ping"}"""
        assertEquals(401, post(port, "/mcp/wrong", ping).first)
        assertEquals(401, post(port, "/mcp", ping).first)
        assertEquals(200, post(port, "/mcp/secret", ping).first)
    }

    @Test fun aProjectCanBeMadeAndGivenText() {
        val made = tools.call("create_project", JSONObject().put("title", "From AI"))
        val id = made.getString("project_id")
        tools.call("add_text", JSONObject().put("project_id", id).put("text", "Hello"))
        val layers = tools.call("get_project", JSONObject().put("project_id", id)).getJSONArray("layers")
        assertEquals(1, layers.length())
        assertEquals("text", layers.getJSONObject(0).getString("kind"))
        assertEquals("Hello", layers.getJSONObject(0).getString("label"))
    }

    @Test fun anOpenProjectIsNotChanged() {
        val id = tools.call("create_project", JSONObject().put("title", "Open")).getString("project_id")
        McpOpenProjects.opened(id)
        try {
            val answer = server.handle("""{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"add_text","arguments":{"project_id":"$id","text":"x"}}}""")
            assertTrue(JSONObject(answer.orEmpty()).getJSONObject("result").getBoolean("isError"))
        } finally {
            McpOpenProjects.closed(id)
        }
    }
}
