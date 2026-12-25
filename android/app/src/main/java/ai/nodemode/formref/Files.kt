package ai.nodemode.formref

import android.content.ContentResolver
import android.content.Context
import android.net.Uri
import android.provider.OpenableColumns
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
    private val unsafe = Regex("[^A-Za-z0-9 ._()-]")
    private val reserved = Regex("[\\p{Cntrl}/\\\\:*?\"<>|]")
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
        val ext = name.substringAfterLast('.', "").takeIf { it.length in 1..9 }?.let { ".$it" }.orEmpty()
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
        try {
            if (connection.responseCode != 200) return null
            val name = (dispositionName(connection.getHeaderField("Content-Disposition")) ?: suggested.ifBlank { "FormRef file" })
                .let { reserved.replace(it, "_").trim('.', ' ') }.ifEmpty { "FormRef file" }.let(::fit)
            val mime = connection.contentType?.substringBefore(';')?.trim().orEmpty().ifEmpty { "application/octet-stream" }
            val outbox = File(context.cacheDir, "Outbox").apply { mkdirs() }
            outbox.listFiles()?.forEach { it.delete() }
            val target = File(outbox, name)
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

    fun copyOut(context: Context, file: File, uri: Uri): Boolean = runCatching {
        context.contentResolver.openOutputStream(uri, "wt")?.use { out -> FileInputStream(file).use { it.copyTo(out) } } != null
    }.getOrDefault(false)
}
