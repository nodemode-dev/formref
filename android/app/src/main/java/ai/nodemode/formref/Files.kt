package ai.nodemode.formref

import android.content.ContentResolver
import android.content.Context
import android.net.Uri
import android.provider.DocumentsContract
import android.provider.OpenableColumns
import android.webkit.CookieManager
import android.webkit.MimeTypeMap
import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream
import java.io.InputStream
import java.io.OutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLDecoder

object Files {
    private const val NAME_MAX = 120
    private const val SIZE_MAX = 256L shl 20
    private const val SAVE_MAX = 2L shl 30
    private const val STEM_BYTES = 200
    private const val STALE_MS = 3_600_000L
    private val unsafe = Regex("[^A-Za-z0-9 ._()-]")
    private val unsafeOut = Regex("[\\p{Cntrl}/\\\\:*?\"<>|]")
    private val boards = listOf(".formref", ".zip", ".istack", ".json", ".bee")
    private val pictures = listOf(".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".bmp", ".svg")
    private val byType = mapOf(
        "application/x-formref" to ".formref",
        "application/zip" to ".zip",
        "application/json" to ".json",
        "image/png" to ".png",
        "image/jpeg" to ".jpg",
        "image/gif" to ".gif",
        "image/webp" to ".webp",
        "image/avif" to ".avif",
        "image/bmp" to ".bmp",
        "image/svg+xml" to ".svg",
    )

    fun home(context: Context): File = context.filesDir.canonicalFile

    fun data(context: Context): File = File(home(context), "FormRef").canonicalFile

    fun inbox(context: Context): File = File(data(context), "Inbox").apply { mkdirs() }

    fun outbox(context: Context): File = File(data(context), "Outbox")

    fun inside(context: Context, path: String): File? {
        val file = runCatching { File(path).canonicalFile }.getOrNull() ?: return null
        val root = outbox(context).canonicalFile
        return file.takeIf { (it.isFile || it.isDirectory) && it.startsWith(root) && it != root }
    }

    fun saveName(given: String, fallback: String): String = fit(unsafeOut.replace(given, "_").trim('.', ' ').ifEmpty { fallback })

    fun mimeOf(name: String): String =
        MimeTypeMap.getSingleton().getMimeTypeFromExtension(name.substringAfterLast('.', "").lowercase()) ?: "application/octet-stream"

    fun displayName(context: Context, uri: Uri): String? = runCatching {
        context.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { cursor ->
            if (cursor.moveToFirst()) cursor.getString(0) else null
        }
    }.getOrNull() ?: uri.lastPathSegment?.substringAfterLast('/')

    private fun copyCapped(input: InputStream, out: OutputStream, cap: Long): Boolean {
        val buffer = ByteArray(64 * 1024)
        var total = 0L
        while (true) {
            val n = input.read(buffer)
            if (n < 0) return true
            total += n
            if (total > cap) return false
            out.write(buffer, 0, n)
        }
    }

    /** A board file or a picture handed over by another app, copied into the data folder's Inbox; content: only. */
    fun bringIn(context: Context, uri: Uri): File? = runCatching {
        if (uri.scheme != ContentResolver.SCHEME_CONTENT) return null
        val given = displayName(context, uri)?.let { unsafe.replace(it, "_").trim('.', ' ') }.orEmpty().take(NAME_MAX)
        val type = context.contentResolver.getType(uri)?.lowercase()
        val lower = given.lowercase()
        val name = when {
            (boards + pictures).any { lower.endsWith(it) } -> given
            byType[type] != null -> given.ifEmpty { "Reference" } + byType[type]
            else -> return null
        }
        val stem = name.substringBeforeLast('.')
        val ext = name.substringAfterLast('.')
        var target = File(inbox(context), name)
        var n = 2
        while (target.exists()) target = File(inbox(context), "$stem ($n).$ext").also { n++ }
        val kept = try {
            context.contentResolver.openInputStream(uri)?.use { input -> FileOutputStream(target).use { copyCapped(input, it, SIZE_MAX) } } == true
        } catch (e: Exception) {
            false
        }
        if (!kept) {
            target.delete()
            return null
        }
        target
    }.getOrNull()

    data class Fetched(val file: File, val name: String, val mime: String)

    private fun dispositionName(header: String?): String? {
        if (header == null) return null
        Regex("filename\\*=UTF-8''([^;]+)", RegexOption.IGNORE_CASE).find(header)?.let { return runCatching { URLDecoder.decode(it.groupValues[1], "UTF-8") }.getOrNull() }
        return Regex("filename=\"?([^\";]+)\"?", RegexOption.IGNORE_CASE).find(header)?.groupValues?.get(1)
    }

    /** Cuts a name before its extension; the file system counts bytes, and most scripts take several per letter. */
    private fun fit(name: String): String {
        val ext = name.substringAfterLast('.', "").takeIf { it.length in 1..12 }?.let { ".$it" }.orEmpty()
        var stem = name.removeSuffix(ext).take(NAME_MAX - ext.length)
        while (stem.toByteArray().size > STEM_BYTES || stem.lastOrNull()?.isHighSurrogate() == true) stem = stem.dropLast(1)
        return stem + ext
    }

    /** A file the engine serves at `origin + path` (an export, a board, an attachment), fetched into the cache folder
     *  with the name the engine gives it, ready for Android's save sheet. */
    fun fetch(context: Context, origin: String, path: String, suggested: String): Fetched? = runCatching {
        if (!path.startsWith("/api/") || path.contains("..")) return null
        val connection = URL(origin + path).openConnection() as HttpURLConnection
        connection.instanceFollowRedirects = false
        connection.connectTimeout = 10_000
        connection.readTimeout = 600_000
        CookieManager.getInstance().getCookie(origin)?.let { connection.setRequestProperty("Cookie", it) }
        try {
            if (connection.responseCode != 200) return null
            val name = saveName(dispositionName(connection.getHeaderField("Content-Disposition")) ?: suggested, "FormRef file")
            val mime = connection.contentType?.substringBefore(';')?.trim().orEmpty().ifEmpty { "application/octet-stream" }
            val outbox = File(context.cacheDir, "Outbox").apply { mkdirs() }
            val now = System.currentTimeMillis()
            outbox.listFiles()?.filter { now - it.lastModified() > STALE_MS }?.forEach { it.delete() }
            val target = File.createTempFile("save", null, outbox)
            val kept = connection.inputStream.use { input -> FileOutputStream(target).use { copyCapped(input, it, SAVE_MAX) } }
            if (!kept) {
                target.delete()
                return null
            }
            Fetched(target, name, mime)
        } finally {
            connection.disconnect()
        }
    }.getOrNull()

    class Copied(val done: Int, val of: Int, val name: String)

    fun copyTree(context: Context, from: File, tree: Uri): Copied {
        val of = from.walkTopDown().onEnter { !isLink(it) }.count { !it.isDirectory || isLink(it) }
        val resolver = context.contentResolver
        val top = runCatching {
            val root = DocumentsContract.buildDocumentUriUsingTree(tree, DocumentsContract.getTreeDocumentId(tree))
            DocumentsContract.createDocument(resolver, root, DocumentsContract.Document.MIME_TYPE_DIR, freeName(from.name, childNames(context, tree)))
        }.getOrNull() ?: return Copied(0, of, from.name)
        var done = 0
        fun into(folder: File, parent: Uri) {
            for (child in folder.listFiles().orEmpty().filterNot(::isLink).sortedBy { it.name }) {
                val mime = if (child.isDirectory) DocumentsContract.Document.MIME_TYPE_DIR else mimeOf(child.name)
                val made = runCatching { DocumentsContract.createDocument(resolver, parent, mime, child.name) }.getOrNull() ?: continue
                if (child.isDirectory) into(child, made) else if (copyOut(context, child, made)) done++
            }
        }
        into(from, top)
        return Copied(done, of, displayName(context, top) ?: from.name)
    }

    private fun isLink(file: File): Boolean = java.nio.file.Files.isSymbolicLink(file.toPath())

    private fun childNames(context: Context, tree: Uri): Set<String> = runCatching {
        val children = DocumentsContract.buildChildDocumentsUriUsingTree(tree, DocumentsContract.getTreeDocumentId(tree))
        context.contentResolver.query(children, arrayOf(DocumentsContract.Document.COLUMN_DISPLAY_NAME), null, null, null)?.use { cursor ->
            generateSequence { if (cursor.moveToNext()) cursor.getString(0).orEmpty() else null }.map { it.lowercase() }.toSet()
        }
    }.getOrNull().orEmpty()

    private fun freeName(name: String, taken: Set<String>): String {
        var free = name
        var n = 2
        while (free.lowercase() in taken) free = "$name (${n++})"
        return free
    }

    fun copyOut(context: Context, file: File, uri: Uri): Boolean = runCatching {
        context.contentResolver.openOutputStream(uri, "wt")?.use { out -> FileInputStream(file).use { it.copyTo(out) } } != null
    }.getOrDefault(false)
}
