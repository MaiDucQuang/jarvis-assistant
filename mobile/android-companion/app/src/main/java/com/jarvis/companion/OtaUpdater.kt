package com.jarvis.companion

import android.content.Context
import android.content.Intent
import androidx.core.content.FileProvider
import okhttp3.OkHttpClient
import okhttp3.Request
import org.json.JSONObject
import java.io.File
import java.security.MessageDigest

class OtaUpdater(private val context: Context) {
    private val client = OkHttpClient()

    data class Manifest(
        val versionName: String,
        val versionCode: Int,
        val apkUrl: String,
        val sha256: String,
        val releaseNotes: String,
    )

    fun fetchManifest(manifestUrl: String): Manifest? {
        val req = Request.Builder().url(manifestUrl).build()
        client.newCall(req).execute().use { resp ->
            if (!resp.isSuccessful) return null
            val body = resp.body?.string() ?: return null
            val json = JSONObject(body)
            return Manifest(
                versionName = json.optString("version_name", "0.1.0"),
                versionCode = json.optInt("version_code", 1),
                apkUrl = json.optString("apk_url", ""),
                sha256 = json.optString("sha256", ""),
                releaseNotes = json.optString("release_notes", ""),
            )
        }
    }

    fun downloadAndVerifyApk(apkUrl: String, expectedSha256: String): File? {
        if (apkUrl.isBlank()) return null
        val dir = File(context.cacheDir, "ota").apply { mkdirs() }
        val outFile = File(dir, "jarvis-update.apk")
        val req = Request.Builder().url(apkUrl).build()
        client.newCall(req).execute().use { resp ->
            if (!resp.isSuccessful) return null
            resp.body?.byteStream()?.use { input ->
                outFile.outputStream().use { output -> input.copyTo(output) }
            }
        }
        if (expectedSha256.isNotBlank() && sha256Of(outFile) != expectedSha256.lowercase()) {
            outFile.delete()
            return null
        }
        return outFile
    }

    fun launchInstaller(apkFile: File) {
        val uri = FileProvider.getUriForFile(context, "${context.packageName}.fileprovider", apkFile)
        val intent = Intent(Intent.ACTION_VIEW).apply {
            setDataAndType(uri, "application/vnd.android.package-archive")
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK)
        }
        context.startActivity(intent)
    }

    private fun sha256Of(file: File): String {
        val digest = MessageDigest.getInstance("SHA-256")
        file.inputStream().use { input ->
            val buf = ByteArray(8192)
            var n: Int
            while (input.read(buf).also { n = it } > 0) {
                digest.update(buf, 0, n)
            }
        }
        return digest.digest().joinToString("") { "%02x".format(it) }
    }
}
