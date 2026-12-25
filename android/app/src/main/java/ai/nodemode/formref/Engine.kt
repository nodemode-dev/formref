package ai.nodemode.formref

import android.content.Context
import android.os.Handler
import android.os.Looper
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import java.util.concurrent.Executors

class Engine(private val context: Context) {
    data class Address(val origin: String, val key: String)

    companion object {
        const val SECRET_ALIAS = "formref-secrets"
        const val MCP_PATH = "/mcp"
        private const val WATCH_MS = 2000L
        private const val MODULE = "formref_android"
    }

    private val worker = Executors.newSingleThreadExecutor { task -> Thread(task, "formref-python").apply { isDaemon = true } }
    private val main = Handler(Looper.getMainLooper())
    private val waiting = mutableListOf<(Result<Address>) -> Unit>()
    private var outcome: Result<Address>? = null
    private var starting = false
    private var turn = 0

    private fun alive(): Boolean = runCatching { Python.getInstance().getModule(MODULE).callAttr("alive").toBoolean() }.getOrDefault(false)

    fun windowScript(done: (String) -> Unit) {
        worker.execute {
            val script = runCatching { Python.getInstance().getModule(MODULE).callAttr("window_script").toString() }.getOrDefault("")
            main.post { done(script) }
        }
    }

    fun whenReady(done: (Result<Address>) -> Unit) {
        outcome?.let { done(it); return }
        waiting.add(done)
        if (starting) return
        starting = true
        val mine = ++turn
        worker.execute {
            val result = runCatching {
                val key = FormSecretKey.load(context, SECRET_ALIAS)
                val said = try {
                    if (!Python.isStarted()) Python.start(AndroidPlatform(context))
                    if (!alive()) runCatching { Python.getInstance().getModule(MODULE).callAttr("stop") }
                    Python.getInstance().getModule(MODULE)
                        .callAttr("start",Files.home(context).absolutePath, context.applicationInfo.nativeLibraryDir, key).toString()
                } finally {
                    key.fill(0)
                }
                val parts = said.split("\n", limit = 2)
                require(parts.size == 2 && parts[0].startsWith("http://127.0.0.1:")) { "the engine gave no address" }
                Address(parts[0], parts[1])
            }
            result.onSuccess { EngineProvider.publish(it.origin, it.key, MCP_PATH) }.onFailure { EngineProvider.clear() }
            if (result.isSuccess) watch(mine)
            main.post {
                if (mine != turn) return@post
                outcome = result.takeIf { it.isSuccess }
                starting = false
                val calls = waiting.toList()
                waiting.clear()
                calls.forEach { it(result) }
            }
        }
    }

    private fun watch(mine: Int) {
        Thread({
            while (alive()) Thread.sleep(WATCH_MS)
            main.post {
                if (mine == turn) {
                    outcome = null
                    EngineProvider.clear()
                }
            }
        }, "formref-engine-watch").apply { isDaemon = true }.start()
    }

    fun stop() {
        turn++
        outcome = null
        starting = false
        waiting.clear()
        EngineProvider.clear()
        worker.execute {
            if (Python.isStarted()) runCatching { Python.getInstance().getModule(MODULE).callAttr("stop") }
            EngineProvider.clear()
        }
    }
}
