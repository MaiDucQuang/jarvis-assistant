package com.jarvis.companion

import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONArray
import org.json.JSONObject
import java.net.URLEncoder

class StandaloneLlmClient {
    private val client = OkHttpClient()

    fun askGemini(apiKey: String, prompt: String): String {
        val cleanKey = apiKey.trim()
        if (cleanKey.isBlank()) {
            return "Chưa kết nối PC và chưa nhập Gemini API Key cho chế độ độc lập."
        }
        return try {
            val encodedKey = URLEncoder.encode(cleanKey, "UTF-8")
            val url =
                "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key=$encodedKey"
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

            client.newCall(req).execute().use { resp ->
                val raw = resp.body?.string().orEmpty()
                if (!resp.isSuccessful) {
                    return "Lỗi Gemini API (${resp.code}): ${raw.take(200)}"
                }
                val root = JSONObject(raw)
                val candidates = root.optJSONArray("candidates")
                if (candidates == null || candidates.length() == 0) {
                    return "Không có phản hồi từ Gemini."
                }
                val content = candidates.getJSONObject(0).optJSONObject("content")
                    ?: return "Phản hồi bị lọc hoặc rỗng."
                val parts = content.optJSONArray("parts") ?: return "Không có nội dung trả về."
                if (parts.length() == 0) return "Không có nội dung trả về."
                parts.getJSONObject(0).optString("text", "").trim()
            }
        } catch (t: Throwable) {
            "Lỗi Standalone AI: ${t.javaClass.simpleName}: ${t.message}"
        }
    }
}
