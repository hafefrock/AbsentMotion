package app.absentmotion.mcp

import java.io.BufferedInputStream
import java.io.ByteArrayOutputStream
import java.io.InputStream
import java.net.InetAddress
import java.net.ServerSocket
import java.net.Socket
import java.security.MessageDigest
import java.util.concurrent.ArrayBlockingQueue
import java.util.concurrent.ThreadPoolExecutor
import java.util.concurrent.TimeUnit
import org.json.JSONArray
import org.json.JSONObject

class McpServer(private val tools: McpTools, private val token: () -> String) {
    private var socket: ServerSocket? = null
    private var workers: ThreadPoolExecutor? = null

    @Synchronized
    fun start(port: Int): Int {
        stop()
        val server = ServerSocket(port, 16, InetAddress.getByName("127.0.0.1"))
        val pool = ThreadPoolExecutor(4, 4, 0L, TimeUnit.MILLISECONDS, ArrayBlockingQueue<Runnable>(32))
        socket = server
        workers = pool
        Thread({
            while (!server.isClosed) {
                val client = runCatching { server.accept() }.getOrNull() ?: continue
                runCatching { pool.execute { serve(client) } }.onFailure { runCatching { client.close() } }
            }
        }, "mcp-accept").apply { isDaemon = true }.start()
        return server.localPort
    }

    @Synchronized
    fun stop() {
        runCatching { socket?.close() }
        workers?.shutdown()
        socket = null
        workers = null
    }

    private fun serve(client: Socket) {
        runCatching {
            client.use {
                it.soTimeout = 15_000
                val input = BufferedInputStream(it.getInputStream())
                val (status, body) = respond(input)
                val bytes = body.toByteArray()
                val head = "HTTP/1.1 $status\r\nContent-Type: application/json\r\nContent-Length: ${bytes.size}\r\nConnection: close\r\n\r\n"
                it.getOutputStream().apply {
                    write(head.toByteArray())
                    write(bytes)
                    flush()
                }
            }
        }
    }

    private fun respond(input: InputStream): Pair<String, String> {
        val request = line(input)?.split(' ')?.takeIf { it.size >= 2 } ?: return "400 Bad Request" to ""
        val headers = HashMap<String, String>()
        while (true) {
            val header = line(input) ?: return "400 Bad Request" to ""
            if (header.isEmpty()) break
            if (headers.size >= 64) return "431 Request Header Fields Too Large" to ""
            val colon = header.indexOf(':')
            if (colon > 0) headers[header.substring(0, colon).trim().lowercase()] = header.substring(colon + 1).trim()
        }
        val path = request[1].substringBefore('?')
        if (path != "/mcp" && !path.startsWith("/mcp/")) return "404 Not Found" to ""
        val given = if (path == "/mcp") headers["authorization"].orEmpty().removePrefix("Bearer ").trim() else path.removePrefix("/mcp/")
        if (!MessageDigest.isEqual(given.toByteArray(), token().toByteArray())) return "401 Unauthorized" to ""
        if (request[0] != "POST") return "405 Method Not Allowed" to ""
        val length = headers["content-length"]?.toIntOrNull() ?: return "411 Length Required" to ""
        if (length < 0 || length > MAX_BODY) return "413 Content Too Large" to ""
        val body = ByteArray(length)
        var read = 0
        while (read < length) {
            val count = input.read(body, read, length - read)
            if (count < 0) return "400 Bad Request" to ""
            read += count
        }
        val answer = handle(String(body)) ?: return "202 Accepted" to ""
        return "200 OK" to answer
    }

    internal fun handle(text: String): String? {
        val message = runCatching { JSONObject(text) }.getOrNull() ?: return failure(JSONObject.NULL, -32700, "Parse error")
        val id = message.opt("id") ?: return null
        val params = message.optJSONObject("params") ?: JSONObject()
        val result = when (message.optString("method")) {
            "initialize" -> JSONObject()
                .put("protocolVersion", params.optString("protocolVersion").takeIf { it in VERSIONS } ?: VERSIONS.first())
                .put("capabilities", JSONObject().put("tools", JSONObject()))
                .put("serverInfo", JSONObject().put("name", "AbsentMotion").put("version", "1"))
            "ping" -> JSONObject()
            "tools/list" -> JSONObject().put("tools", tools.list())
            "tools/call" -> callTool(params)
            else -> return failure(id, -32601, "Method not found")
        }
        return JSONObject().put("jsonrpc", "2.0").put("id", id).put("result", result).toString()
    }

    private fun callTool(params: JSONObject): JSONObject {
        val outcome = runCatching { tools.call(params.optString("name"), params.optJSONObject("arguments") ?: JSONObject()) }
        val text = outcome.fold({ it.toString() }, { if (it is McpToolError) it.message.orEmpty() else "The tool failed." })
        return JSONObject().put("content", JSONArray().put(JSONObject().put("type", "text").put("text", text))).put("isError", outcome.isFailure)
    }

    private fun failure(id: Any, code: Int, message: String): String =
        JSONObject().put("jsonrpc", "2.0").put("id", id).put("error", JSONObject().put("code", code).put("message", message)).toString()

    private fun line(input: InputStream): String? {
        val bytes = ByteArrayOutputStream()
        while (bytes.size() < 8192) {
            val next = input.read()
            if (next < 0) return null
            if (next == '\n'.code) return bytes.toString("ISO-8859-1").trimEnd('\r')
            bytes.write(next)
        }
        return null
    }

    private companion object {
        const val MAX_BODY = 1 shl 20
        val VERSIONS = listOf("2025-06-18", "2025-03-26", "2024-11-05", "2025-11-25")
    }
}
