package ai.nodemode.formref

import android.annotation.SuppressLint
import android.content.ActivityNotFoundException
import android.content.ContentResolver
import android.content.Intent
import android.content.res.Configuration
import android.graphics.Color
import android.hardware.input.InputManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.util.Log
import android.view.InputDevice
import android.view.View
import android.view.ViewGroup
import android.webkit.CookieManager
import android.webkit.JavascriptInterface
import android.webkit.RenderProcessGoneDetail
import android.webkit.URLUtil
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import androidx.activity.OnBackPressedCallback
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import androidx.webkit.ScriptHandler
import androidx.webkit.WebViewCompat
import androidx.webkit.WebViewFeature
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.util.concurrent.Executors

class MainActivity : AppCompatActivity() {
    private companion object {
        var windows = 0
    }

    private class Saving(val file: File, val name: String, val answer: (String) -> Unit)

    private lateinit var root: FrameLayout
    private var web: WebView? = null
    private var origin: String? = null
    private var shown = false
    private var loaded = false
    private val incoming = mutableListOf<String>()
    private val io = Executors.newSingleThreadExecutor()
    private var choosing: ValueCallback<Array<Uri>>? = null
    private var saving: Saving? = null
    private var savingFolder: Saving? = null
    private var told = ""
    private var platform: ScriptHandler? = null
    private var asking: String? = null

    private val allow = registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        asking?.let { done(it, if (granted) "yes" else "") }
        asking = null
    }

    private val devices = object : InputManager.InputDeviceListener {
        override fun onInputDeviceAdded(deviceId: Int) = reform()
        override fun onInputDeviceRemoved(deviceId: Int) = reform()
        override fun onInputDeviceChanged(deviceId: Int) = reform()
    }

    private val chooser = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        val callback = choosing ?: return@registerForActivityResult
        choosing = null
        val data = result.data
        val clips = data?.clipData
        val picked = when {
            result.resultCode != RESULT_OK -> null
            clips != null -> Array(clips.itemCount) { clips.getItemAt(it).uri }
            data?.data != null -> arrayOf(data.data!!)
            else -> null
        }
        callback.onReceiveValue(picked)
    }

    private val saver = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        val job = saving ?: return@registerForActivityResult
        saving = null
        val uri = result.data?.data
        if (result.resultCode != RESULT_OK || uri == null) {
            job.answer("")
            return@registerForActivityResult
        }
        io.execute {
            val ok = Files.copyOut(this, job.file, uri)
            val label = if (ok) Files.displayName(this, uri) ?: job.name else ""
            runOnUiThread {
                if (!ok) saveFailed()
                job.answer(label)
            }
        }
    }

    private val folderSaver = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        val job = savingFolder ?: return@registerForActivityResult
        savingFolder = null
        val tree = result.data?.data
        if (result.resultCode != RESULT_OK || tree == null) {
            job.answer("")
            return@registerForActivityResult
        }
        io.execute {
            val got = Files.copyTree(this, job.file, tree)
            val said = JSONObject().put("files", got.done).put("of", got.of).put("name", got.name).toString()
            runOnUiThread { job.answer(said) }
        }
    }

    private fun saveFailed() = Toast.makeText(this, R.string.save_failed, Toast.LENGTH_LONG).show()

    private fun saveFile(file: File, name: String, mime: String, answer: (String) -> Unit) {
        saving?.answer?.invoke("")
        saving = Saving(file, name, answer)
        val type = if (name.contains('.')) Files.mimeOf(name) else mime.ifBlank { "application/octet-stream" }
        val ask = Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType(type).putExtra(Intent.EXTRA_TITLE, name)
        try {
            saver.launch(ask)
        } catch (_: ActivityNotFoundException) {
            saving = null
            saveFailed()
            answer("")
        }
    }

    private fun saveServed(path: String, name: String, answer: (String) -> Unit) {
        val here = origin ?: return answer("")
        io.execute {
            val fetched = Files.fetch(this, here, path, name)
            runOnUiThread {
                if (fetched == null) {
                    saveFailed()
                    answer("")
                } else saveFile(fetched.file, fetched.name, fetched.mime, answer)
            }
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        windows++
        root = FrameLayout(this).apply { setBackgroundColor(Color.BLACK) }
        setContentView(root)
        ViewCompat.setOnApplyWindowInsetsListener(root) { view, insets ->
            val bars = insets.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout() or WindowInsetsCompat.Type.ime())
            view.setPadding(bars.left, bars.top, bars.right, bars.bottom)
            WindowInsetsCompat.CONSUMED
        }
        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                val view = web
                if (view != null && view.canGoBack()) view.goBack() else moveTaskToBack(true)
            }
        })
        take(intent)
        begin()
    }

    private fun begin() {
        if (!WebViewFeature.isFeatureSupported(WebViewFeature.DOCUMENT_START_SCRIPT)) {
            say(getString(R.string.webview_old), false)
            return
        }
        val engine = (application as FormrefApp).engine
        engine.whenReady { result ->
            if (isDestroyed) return@whenReady
            result.onSuccess { address ->
                engine.windowScript { kept -> if (!isDestroyed) open(address, kept) }
            }.onFailure {
                if (it is SecretKeyError) say(it.message.orEmpty())
                else say(getString(R.string.engine_failed, it.message ?: it.javaClass.simpleName))
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        take(intent)
    }

    override fun onConfigurationChanged(newConfig: Configuration) {
        super.onConfigurationChanged(newConfig)
        reform()
    }

    override fun onStart() {
        super.onStart()
        (getSystemService(INPUT_SERVICE) as InputManager).registerInputDeviceListener(devices, null)
        web?.onResume()
        reform()
    }

    override fun onResume() {
        super.onResume()
        web?.evaluateJavascript("window.dispatchEvent(new CustomEvent('form-resume'));", null)
    }

    override fun onStop() {
        web?.onPause()
        (getSystemService(INPUT_SERVICE) as InputManager).unregisterInputDeviceListener(devices)
        super.onStop()
    }

    private fun pointer(): Boolean = InputDevice.getDeviceIds().any { id ->
        InputDevice.getDevice(id)?.let {
            !it.isVirtual && !it.supportsSource(InputDevice.SOURCE_TOUCHSCREEN) && !it.supportsSource(InputDevice.SOURCE_STYLUS) &&
                (it.supportsSource(InputDevice.SOURCE_MOUSE) || it.supportsSource(InputDevice.SOURCE_TOUCHPAD))
        } == true
    }

    private fun keyboard(): Boolean = resources.configuration.keyboard == Configuration.KEYBOARD_QWERTY &&
        resources.configuration.hardKeyboardHidden != Configuration.HARDKEYBOARDHIDDEN_YES

    private fun formFactor(): String {
        val wide = resources.configuration.screenWidthDp
        return when {
            wide >= 1024 && pointer() -> "desktop"
            wide >= 600 -> "tablet"
            else -> "phone"
        }
    }

    private fun platformScript(): String =
        "window.__FORM_PLATFORM__ = Object.freeze({os: \"android\", form: \"${formFactor()}\", keyboard: ${keyboard()}});"

    private fun reform() {
        val view = web ?: return
        val here = origin ?: return
        val now = platformScript()
        if (now == told) return
        told = now
        platform?.remove()
        platform = WebViewCompat.addDocumentStartJavaScript(view, now, setOf(here))
        view.evaluateJavascript("${now}window.dispatchEvent(new CustomEvent('form-platform'));", null)
    }

    override fun onDestroy() {
        web?.let {
            root.removeView(it)
            it.destroy()
        }
        web = null
        windows--
        if (isFinishing && windows == 0) (application as FormrefApp).engine.stop()
        super.onDestroy()
    }

    private fun say(text: String, again: Boolean = true) {
        val gap = (24 * resources.displayMetrics.density).toInt()
        val column = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(gap, gap, gap, gap)
        }
        column.addView(TextView(this).apply {
            setTextColor(Color.rgb(237, 237, 237))
            textSize = 16f
            setTextIsSelectable(true)
            this.text = text
        })
        if (again) column.addView(Button(this).apply {
            setText(R.string.try_again)
            setOnClickListener {
                isEnabled = false
                begin()
            }
        }, LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply { topMargin = gap })
        root.removeAllViews()
        root.addView(ScrollView(this).apply { addView(column) })
    }

    private fun take(intent: Intent?) {
        if (intent == null) return
        val uris: List<Uri> = when (intent.action) {
            Intent.ACTION_VIEW -> listOfNotNull(intent.data)
            Intent.ACTION_SEND -> listOfNotNull(if (Build.VERSION.SDK_INT >= 33) intent.getParcelableExtra(Intent.EXTRA_STREAM, Uri::class.java)
                else @Suppress("DEPRECATION") intent.getParcelableExtra(Intent.EXTRA_STREAM))
            Intent.ACTION_SEND_MULTIPLE -> (if (Build.VERSION.SDK_INT >= 33) intent.getParcelableArrayListExtra(Intent.EXTRA_STREAM, Uri::class.java)
                else @Suppress("DEPRECATION") intent.getParcelableArrayListExtra(Intent.EXTRA_STREAM)).orEmpty()
            else -> emptyList()
        }
        if (uris.isEmpty()) return
        intent.action = Intent.ACTION_MAIN
        if (uris.any { it.scheme != ContentResolver.SCHEME_CONTENT }) {
            Toast.makeText(this, R.string.open_failed, Toast.LENGTH_LONG).show()
            return
        }
        io.execute {
            val names = uris.mapNotNull { Files.bringIn(this, it)?.name }
            runOnUiThread {
                when {
                    names.size < uris.size && names.isEmpty() -> Toast.makeText(this, R.string.open_failed, Toast.LENGTH_LONG).show()
                    loaded -> hand(names)
                    else -> incoming.addAll(names)
                }
                if (names.isNotEmpty() && names.size < uris.size) Toast.makeText(this, R.string.open_failed, Toast.LENGTH_LONG).show()
            }
        }
    }

    private fun hand(names: List<String>) {
        val list = JSONArray(names).toString()
        web?.evaluateJavascript("(function f(n){if(window.__formrefOpen)window.__formrefOpen($list);else if(n<120)setTimeout(function(){f(n+1)},250)})(0)", null)
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun open(address: Engine.Address, kept: String) {
        origin = address.origin
        val view = WebView(this)
        web = view
        view.setBackgroundColor(Color.BLACK)
        view.visibility = View.INVISIBLE
        view.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            allowFileAccess = false
            allowContentAccess = true
            setSupportMultipleWindows(false)
            setSupportZoom(false)
            builtInZoomControls = false
            displayZoomControls = false
            textZoom = 100
            mediaPlaybackRequiresUserGesture = true
            userAgentString = "$userAgentString FormRef-Android/${BuildConfig.VERSION_NAME}"
        }
        val quoted = JSONObject.quote(address.origin)
        WebViewCompat.addDocumentStartJavaScript(view, "(function(){if(location.origin!==$quoted)return;window.__FORMREF_WINDOW_KEY=${JSONObject.quote(address.key)};})();", setOf(address.origin))
        if (kept.isNotEmpty()) WebViewCompat.addDocumentStartJavaScript(view, kept, setOf(address.origin))
        told = platformScript()
        platform = WebViewCompat.addDocumentStartJavaScript(view, told, setOf(address.origin))
        view.addJavascriptInterface(Bridge(), "FormrefAndroid")
        view.setDownloadListener { url, _, disposition, mime, _ ->
            if (!ours(Uri.parse(url))) {
                Log.w("FormRef", "a download nobody handles: $mime ${url.substringBefore(':').take(20)}")
                Toast.makeText(this, R.string.download_unhandled, Toast.LENGTH_LONG).show()
                return@setDownloadListener
            }
            saveServed(url.removePrefix(address.origin).substringBefore('#'), URLUtil.guessFileName(url, disposition, mime)) {}
        }
        view.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                if (ours(request.url)) return false
                runCatching { startActivity(Intent(Intent.ACTION_VIEW, request.url).addCategory(Intent.CATEGORY_BROWSABLE)) }
                return true
            }

            override fun onPageFinished(view: WebView, url: String?) {
                if (!ours(Uri.parse(url ?: ""))) return
                loaded = true
                if (!shown) {
                    shown = true
                    view.visibility = View.VISIBLE
                }
                if (incoming.isNotEmpty()) {
                    hand(incoming.toList())
                    incoming.clear()
                }
            }

            override fun onRenderProcessGone(view: WebView, detail: RenderProcessGoneDetail): Boolean {
                root.removeView(view)
                view.destroy()
                web = null
                loaded = false
                shown = false
                recreate()
                return true
            }
        }
        view.webChromeClient = object : WebChromeClient() {
            override fun onShowFileChooser(view: WebView, callback: ValueCallback<Array<Uri>>, params: FileChooserParams): Boolean {
                choosing?.onReceiveValue(null)
                choosing = callback
                val pick = Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).apply {
                    type = "*/*"
                    putExtra(Intent.EXTRA_ALLOW_MULTIPLE, params.mode == FileChooserParams.MODE_OPEN_MULTIPLE)
                }
                return try {
                    chooser.launch(pick)
                    true
                } catch (_: ActivityNotFoundException) {
                    choosing = null
                    false
                }
            }
        }
        root.removeAllViews()
        root.addView(view, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        CookieManager.getInstance().setCookie(address.origin, "formref-window=${address.key}; HttpOnly; SameSite=Strict; Path=/") {
            if (web === view) view.loadUrl(Uri.parse(address.origin).buildUpon().path("/").build().toString())
        }
    }

    private fun ours(uri: Uri): Boolean {
        val here = origin?.let { Uri.parse(it) } ?: return false
        return uri.scheme == "http" && uri.host == here.host && uri.port == here.port
    }

    private fun done(token: String, text: String) {
        web?.evaluateJavascript("window.__formrefAndroidDone && window.__formrefAndroidDone(${JSONObject.quote(token)}, ${JSONObject.quote(text)})", null)
    }

    private fun onOurs(token: String, action: () -> Unit) {
        runOnUiThread {
            val view = web
            if (view == null || !ours(Uri.parse(view.url ?: ""))) {
                done(token, "")
                return@runOnUiThread
            }
            action()
        }
    }

    inner class Bridge {
        @JavascriptInterface
        fun save(token: String, path: String, name: String) = save(token, path, name, "")

        @JavascriptInterface
        fun save(token: String, path: String, name: String, mime: String) = onOurs(token) {
            if (path.startsWith("/api/")) {
                saveServed(path, name) { done(token, it) }
                return@onOurs
            }
            val file = Files.inside(this@MainActivity, path)?.takeIf { it.isFile }
            if (file == null) {
                saveFailed()
                done(token, "")
                return@onOurs
            }
            saveFile(file, Files.saveName(name, file.name), mime) { done(token, it) }
        }

        @JavascriptInterface
        fun saveFolder(token: String, path: String) = onOurs(token) {
            val folder = Files.inside(this@MainActivity, path)?.takeIf { it.isDirectory }
            if (folder == null) {
                saveFailed()
                done(token, "")
                return@onOurs
            }
            savingFolder?.answer?.invoke("")
            savingFolder = Saving(folder, folder.name) { done(token, it) }
            try {
                folderSaver.launch(Intent(Intent.ACTION_OPEN_DOCUMENT_TREE))
            } catch (_: ActivityNotFoundException) {
                savingFolder = null
                saveFailed()
                done(token, "")
            }
        }

        @JavascriptInterface
        fun termuxProbe(token: String) = onOurs(token) {
            Termux.probe(this@MainActivity) { state -> done(token, state.json()) }
        }

        @JavascriptInterface
        fun termuxAllow(token: String) = onOurs(token) {
            asking?.let { done(it, "") }
            asking = token
            allow.launch(Termux.PERMISSION)
        }

        @JavascriptInterface
        fun termuxStart(token: String, id: String) = onOurs(token) {
            done(token, if (Termux.start(this@MainActivity, id)) "ok" else "")
        }
    }
}
