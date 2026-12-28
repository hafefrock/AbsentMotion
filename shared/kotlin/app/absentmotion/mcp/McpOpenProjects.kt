package app.absentmotion.mcp

object McpOpenProjects {
    private val open = HashMap<String, Int>()

    @Synchronized fun opened(id: String) {
        open[id] = (open[id] ?: 0) + 1
    }

    @Synchronized fun closed(id: String) {
        val left = (open[id] ?: return) - 1
        if (left > 0) open[id] = left else open.remove(id)
    }

    @Synchronized fun isOpen(id: String): Boolean = id in open
}
