package app.absentmotion.mcp

import app.absentmotion.effects.EffectCatalog
import app.absentmotion.library.ProjectStore
import app.absentmotion.model.Layer
import app.absentmotion.model.Scene
import app.absentmotion.model.XmlNode
import app.absentmotion.model.addEffect
import app.absentmotion.model.withContent
import app.absentmotion.ui.editor.effects.blockedCategory
import app.absentmotion.ui.editor.effects.usable
import org.json.JSONArray
import org.json.JSONObject

class McpToolError(message: String) : Exception(message)

class McpTools(private val store: ProjectStore, loadEffects: () -> EffectCatalog) {
    private val effects by lazy(loadEffects)

    fun list(): JSONArray = JSONArray()
        .put(tool("list_projects", "List the projects on this device with their id, title, size, frame rate and length.", emptyMap()))
        .put(tool("get_project", "Show one project: its size and every layer with id, kind, label, times in milliseconds and effects.", mapOf("project_id" to "string"), "project_id"))
        .put(tool("create_project", "Create an empty project. Width and height default to 1080x1920, fps to 30, background to #000000.", mapOf("title" to "string", "width" to "integer", "height" to "integer", "fps" to "integer", "background" to "string"), "title"))
        .put(tool("add_text", "Add a text layer. x and y are pixels from the top left and default to the centre. Colour is #RRGGBB.", mapOf("project_id" to "string", "text" to "string", "start_ms" to "integer", "duration_ms" to "integer", "x" to "number", "y" to "number", "size" to "number", "color" to "string"), "project_id", "text"))
        .put(tool("search_effects", "Find effects by name. Returns ids to use with add_effect.", mapOf("query" to "string"), "query"))
        .put(tool("add_effect", "Add an effect with its default settings to a layer.", mapOf("project_id" to "string", "layer_id" to "integer", "effect_id" to "string"), "project_id", "layer_id", "effect_id"))

    @Synchronized
    fun call(name: String, arguments: JSONObject): JSONObject = when (name) {
        "list_projects" -> listProjects()
        "get_project" -> describe(arguments.text("project_id"), load(arguments.text("project_id")))
        "create_project" -> createProject(arguments)
        "add_text" -> addText(arguments)
        "search_effects" -> searchEffects(arguments.text("query"))
        "add_effect" -> addEffect(arguments)
        else -> throw McpToolError("Unknown tool: $name")
    }

    private fun listProjects() = JSONObject().put("projects", JSONArray(store.list().map {
        JSONObject().put("project_id", it.id).put("title", it.title).put("width", it.width).put("height", it.height).put("fps", it.fps).put("duration_ms", it.durationMs)
    }))

    private fun describe(id: String, scene: Scene) = JSONObject()
        .put("project_id", id).put("title", scene.title).put("width", scene.width).put("height", scene.height)
        .put("fps", scene.fps).put("duration_ms", scene.totalTime)
        .put("layers", JSONArray(scene.layers.map { layer ->
            JSONObject().put("layer_id", layer.id).put("kind", layer.kind).put("label", layer.label)
                .put("start_ms", layer.startTime).put("end_ms", layer.endTime)
                .put("effects", JSONArray(layer.node.children.filter { it.name == "effect" }.mapNotNull { it["id"] }))
        }))

    private fun createProject(arguments: JSONObject): JSONObject {
        val title = arguments.text("title").take(120)
        val width = arguments.whole("width", 1080, 16..4096)
        val height = arguments.whole("height", 1920, 16..4096)
        val fps = arguments.whole("fps", 30, 1..120)
        val id = store.create(Scene.create(title, width, height, fps, colour(arguments, "background", 0xFF000000.toInt())))
        return JSONObject().put("project_id", id)
    }

    private fun addText(arguments: JSONObject): JSONObject {
        val id = arguments.text("project_id")
        val scene = editable(id)
        val start = arguments.whole("start_ms", 0, 0..MAX_MS)
        val duration = arguments.whole("duration_ms", 3000, 1..MAX_MS)
        val x = arguments.decimal("x", scene.width / 2f)
        val y = arguments.decimal("y", scene.height / 2f)
        val size = arguments.decimal("size", 18f)
        if (size <= 0f) throw McpToolError("size must be above 0")
        val layerId = scene.freeLayerId()
        val first = scene.frameStart(scene.frameAt(start))
        val layer = Layer(XmlNode("text", linkedMapOf("id" to "$layerId",
            "startTime" to "$first", "endTime" to "${scene.endTimeFor(scene.frameAt(first), duration)}",
            "fillType" to "color", "mediaFillMode" to "fill", "size" to "$size",
            "font" to "googlefonts?name=Roboto&weight=400", "wrapWidth" to "${scene.width}", "align" to "center", "textMetrics" to "pixel")))
            .withTransform("location", x, y, 0f)
            .withFill("color", colour(arguments, "color", 0xFFFFFFFF.toInt()))
            .withContent(arguments.text("text").take(5000))
        store.save(id, scene.add(layer))
        return JSONObject().put("layer_id", layerId)
    }

    private fun searchEffects(query: String) = JSONObject().put("effects", JSONArray(effects.search(query).filter { it.available }.take(25).map {
        JSONObject().put("effect_id", it.id).put("name", it.name).put("description", it.description)
    }))

    private fun addEffect(arguments: JSONObject): JSONObject {
        val id = arguments.text("project_id")
        val scene = editable(id)
        val layerId = arguments.optLong("layer_id", Long.MIN_VALUE)
        val layer = scene.layer(layerId) ?: throw McpToolError("No layer with that layer_id. Call get_project.")
        val effectId = arguments.text("effect_id")
        val effect = effects.find(effectId) ?: throw McpToolError("No effect with that effect_id. Call search_effects.")
        if (!effect.usable(blockedCategory(layer), layer.kind)) throw McpToolError("That effect cannot be used on this layer.")
        store.save(id, scene.update(layerId) { it.addEffect(effect.instance(effect.presets.firstOrNull(), it.endTime - it.startTime)) })
        return JSONObject().put("added", effect.name)
    }

    private fun load(id: String): Scene {
        if (store.list().none { it.id == id }) throw McpToolError("No project with that project_id. Call list_projects.")
        return store.load(id) ?: throw McpToolError("The project could not be read.")
    }

    private fun editable(id: String): Scene {
        load(id)
        if (McpOpenProjects.isOpen(id)) throw McpToolError("This project is open in the editor. Ask the user to close it first.")
        return store.text(id)?.let { Scene.parse(it) } ?: throw McpToolError("The project could not be read.")
    }

    private fun tool(name: String, description: String, properties: Map<String, String>, vararg required: String): JSONObject {
        val fields = JSONObject()
        for ((key, type) in properties) fields.put(key, JSONObject().put("type", type))
        return JSONObject().put("name", name).put("description", description)
            .put("inputSchema", JSONObject().put("type", "object").put("properties", fields).put("required", JSONArray(required.toList())))
    }

    private fun JSONObject.text(key: String): String = (opt(key) as? String)?.takeIf { it.isNotBlank() } ?: throw McpToolError("$key is required")

    private fun JSONObject.decimal(key: String, fallback: Float): Float {
        if (!has(key)) return fallback
        val value = optDouble(key)
        if (!value.isFinite()) throw McpToolError("$key must be a number")
        return value.toFloat()
    }

    private fun JSONObject.whole(key: String, fallback: Int, allowed: IntRange): Int {
        val value = decimal(key, fallback.toFloat()).toInt()
        if (value !in allowed) throw McpToolError("$key must be from ${allowed.first} to ${allowed.last}")
        return value
    }

    private fun colour(arguments: JSONObject, key: String, fallback: Int): Int {
        if (!arguments.has(key)) return fallback
        val hex = arguments.text(key).removePrefix("#")
        val rgb = hex.takeIf { it.length == 6 }?.toIntOrNull(16) ?: throw McpToolError("$key must look like #RRGGBB")
        return rgb or 0xFF000000.toInt()
    }

    private companion object {
        const val MAX_MS = 3_600_000
    }
}
