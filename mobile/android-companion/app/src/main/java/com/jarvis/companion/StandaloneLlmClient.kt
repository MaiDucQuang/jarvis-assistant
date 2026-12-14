package com.jarvis.companion

import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONArray
import org.json.JSONObject

class StandaloneLlmClient {
    private val client = OkHttpClient()

    fun askGemini(apiKey: String, prompt: String): String {
        if (apiKey.isBlank()) {
            return "Chưa kết nối PC và chưa nhập Gemini API Key cho chế độ độc lập."
        }
        val url =
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key=$apiKey"
        val bodyJson = JSONObject().apply {
            put(
                "systemInstruction",
                JSONObject().put(
                    "parts",
                    JSONArray().put(
                        JSONObject().put(
                            "text",
                            "You are J.A.R.V.I.S., a calm, witty AI assistant running standalone on the user's Redmi Note 13 Pro 5G. Reply concisely in the user's language (Vietnamese or English)."
                        )
                    )
                )
            )
            put(
                "contents",
                JSONArray().put(
                    JSONObject().put(
                        "parts",
                        JSONArray().put(JSONObject().put("text", prompt))
                    )
                )
            )
        }
        val req = Request.Builder()
            .url(url)
            .post(bodyJson.toString().toRequestBody("application/json".toMediaType()))
            .build()

        return try {
            client.newCall(req).execute().use { resp ->
                val raw = resp.body?.string().orEmpty()
                if (!resp.isSuccessful) {
                    return "Lỗi Gemini API (${resp.code}): ${raw.take(180)}"
                }
                val root = JSONObject(raw)
                val candidates = root.optJSONArray("candidates") ?: return "Không có phản hồi."
                val parts = candidates.getJSONObject(0).getJSONObject("content").getJSONArray("parts")
                parts.getJSONObject(0).optString("text", "").trim()
            }
        } catch (e: Exception) {
            "Lỗi kết nối Standalone AI: ${e.message}"
        }
    }
}
