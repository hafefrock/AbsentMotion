package app.absentmotion.platform

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.enableEdgeToEdge
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.res.stringResource
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat
import app.absentmotion.R
import app.absentmotion.effects.EffectCatalog
import app.absentmotion.library.ProjectStore
import app.absentmotion.mcp.McpServer
import app.absentmotion.mcp.McpTools
import app.absentmotion.ui.home.ActionRow
import app.absentmotion.ui.home.SwitchRow
import java.security.SecureRandom

internal object SystemBars {
    private const val CLEAR = 0
    private const val LIGHT_SCRIM = 0xE6FFFFFF.toInt()
    private const val DARK_SCRIM = 0x66000000

    private var screen = true
    var cover: Boolean? = null
        private set
    private val light get() = cover ?: screen

    private val status = SystemBarStyle.auto(CLEAR, CLEAR) { !light }
    private val navigation = SystemBarStyle.auto(LIGHT_SCRIM, DARK_SCRIM) { !light }

    fun screen(activity: ComponentActivity, light: Boolean) {
        screen = light
        activity.enableEdgeToEdge(status, navigation)
    }

    fun cover(activity: ComponentActivity, light: Boolean?) {
        cover = light
        activity.enableEdgeToEdge(status, navigation)
    }
}

object McpHost {
    const val PORT = 8766

    var running by mutableStateOf(false)
        internal set

    private fun prefs(context: Context) = context.applicationContext.getSharedPreferences("mcp", Context.MODE_PRIVATE)

    fun token(context: Context): String = prefs(context).getString("token", null) ?: newToken(context)

    fun newToken(context: Context): String {
        val bytes = ByteArray(24).also { SecureRandom().nextBytes(it) }
        val token = bytes.joinToString("") { "%02x".format(it) }
        prefs(context).edit().putString("token", token).apply()
        return token
    }

    fun address(context: Context): String = "http://127.0.0.1:$PORT/mcp/${token(context)}"

    fun setOn(context: Context, on: Boolean) {
        val intent = Intent(context.applicationContext, McpService::class.java)
        if (on) ContextCompat.startForegroundService(context.applicationContext, intent)
        else context.applicationContext.stopService(intent)
    }
}

@Composable
fun McpRows() {
    val context = LocalContext.current
    @Suppress("DEPRECATION") val clipboard = androidx.compose.ui.platform.LocalClipboardManager.current
    SwitchRow(stringResource(R.string.mcp_server), McpHost.running, enabled = true) { McpHost.setOn(context, it) }
    if (McpHost.running) {
        ActionRow(stringResource(R.string.mcp_server_copy), chevron = false) {
            clipboard.setText(androidx.compose.ui.text.AnnotatedString(McpHost.address(context)))
        }
    }
}

class McpService : Service() {
    private var server: McpServer? = null

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val notification = notification()
        if (Build.VERSION.SDK_INT >= 34) startForeground(NOTIFICATION, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE)
        else startForeground(NOTIFICATION, notification)
        if (server == null) {
            val context = applicationContext
            val started = McpServer(McpTools(ProjectStore(context)) { EffectCatalog.read(context) }) { McpHost.token(context) }
            if (runCatching { started.start(McpHost.PORT) }.isSuccess) {
                server = started
                McpHost.running = true
            } else stopSelf()
        }
        return START_NOT_STICKY
    }

    override fun onDestroy() {
        server?.stop()
        server = null
        McpHost.running = false
        super.onDestroy()
    }

    private fun notification(): Notification {
        getSystemService(NotificationManager::class.java)
            .createNotificationChannel(NotificationChannel(CHANNEL, getString(R.string.mcp_server), NotificationManager.IMPORTANCE_LOW))
        val open = packageManager.getLaunchIntentForPackage(packageName)?.let { PendingIntent.getActivity(this, 0, it, PendingIntent.FLAG_IMMUTABLE) }
        return NotificationCompat.Builder(this, CHANNEL)
            .setSmallIcon(android.R.drawable.stat_notify_sync)
            .setContentTitle(getString(R.string.mcp_server))
            .setContentText("127.0.0.1:${McpHost.PORT}")
            .setOngoing(true)
            .setContentIntent(open)
            .build()
    }

    private companion object {
        const val CHANNEL = "mcp"
        const val NOTIFICATION = 8766
    }
}
