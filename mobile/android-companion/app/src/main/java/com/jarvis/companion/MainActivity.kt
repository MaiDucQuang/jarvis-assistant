package com.jarvis.companion

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.hardware.ConsumerIrManager
import android.os.Bundle
import android.speech.RecognizerIntent
import android.speech.tts.TextToSpeech
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import org.json.JSONArray
import org.json.JSONObject
import java.util.Locale

class MainActivity : AppCompatActivity(), TextToSpeech.OnInitListener {
    private val client = OkHttpClient()
    private val standaloneLlm = StandaloneLlmClient()
    private var webSocket: WebSocket? = null
    private var isPcConnected = false
    private var irManager: ConsumerIrManager? = null
    private var tts: TextToSpeech? = null

    private lateinit var hostInput: EditText
    private lateinit var apiKeyInput: EditText
    private lateinit var chatInput: EditText
    private lateinit var statusView: TextView
    private lateinit var transcriptView: TextView
    private lateinit var scrollView: ScrollView

    private val speechLauncher = registerForActivityResult(
        ActivityResultContracts.StartActivityForResult()
    ) { result ->
        if (result.resultCode == Activity.RESULT_OK) {
            val matches = result.data?.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)
            val spoken = matches?.firstOrNull().orEmpty().trim()
            if (spoken.isNotEmpty()) {
                sendMessage(spoken, mode = "voice")
            }
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        irManager = getSystemService(Context.CONSUMER_IR_SERVICE) as? ConsumerIrManager
        tts = TextToSpeech(this, this)

        val prefs = getSharedPreferences("jarvis_prefs", Context.MODE_PRIVATE)
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(32, 40, 32, 32)
        }

        hostInput = EditText(this).apply {
            setText(prefs.getString("pc_host", "192.168.1.100:8765"))
            hint = "PC Host:Port (optional)"
        }
        apiKeyInput = EditText(this).apply {
            setText(prefs.getString("gemini_api_key", ""))
            hint = "Gemini API Key (for Standalone mode)"
        }
        statusView = TextView(this).apply {
            text = "Standalone Ready (IR: ${irManager?.hasIrEmitter() == true})"
        }

        val topBtns = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        val connectBtn = Button(this).apply {
            text = "Connect PC"
            setOnClickListener {
                savePrefs()
                connectWs(hostInput.text.toString().trim())
            }
        }
        val otaBtn = Button(this).apply {
            text = "Check OTA"
            setOnClickListener {
                savePrefs()
                checkOta("http://${hostInput.text.toString().trim()}/api/mobile/ota/latest")
            }
        }
        topBtns.addView(connectBtn)
        topBtns.addView(otaBtn)

        transcriptView = TextView(this).apply { textSize = 14f }
        scrollView = ScrollView(this).apply {
            addView(transcriptView)
        }
        val scrollParams = LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT,
            0,
            1f
        )
        scrollView.layoutParams = scrollParams

        val bottomRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        chatInput = EditText(this).apply {
            hint = "Hỏi J.A.R.V.I.S..."
            layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f)
        }
        val sendBtn = Button(this).apply {
            text = "Send"
            setOnClickListener {
                val txt = chatInput.text.toString().trim()
                if (txt.isNotEmpty()) {
                    chatInput.setText("")
                    sendMessage(txt, mode = "text")
                }
            }
        }
        val micBtn = Button(this).apply {
            text = "Mic"
            setOnClickListener { startVoiceInput() }
        }
        bottomRow.addView(chatInput)
        bottomRow.addView(sendBtn)
        bottomRow.addView(micBtn)

        root.addView(hostInput)
        root.addView(apiKeyInput)
        root.addView(topBtns)
        root.addView(statusView)
        root.addView(scrollView)
        root.addView(bottomRow)
        setContentView(root)
    }

    override fun onInit(status: Int) {
        if (status == TextToSpeech.SUCCESS) {
            tts?.language = Locale("vi", "VN")
        }
    }

    private fun savePrefs() {
        getSharedPreferences("jarvis_prefs", Context.MODE_PRIVATE).edit()
            .putString("pc_host", hostInput.text.toString().trim())
            .putString("gemini_api_key", apiKeyInput.text.toString().trim())
            .apply()
    }

    private fun appendChat(prefix: String, text: String) {
        runOnUiThread {
            transcriptView.append("$prefix: $text\n\n")
            scrollView.post { scrollView.fullScroll(ScrollView.FOCUS_DOWN) }
        }
    }

    private fun startVoiceInput() {
        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            putExtra(RecognizerIntent.EXTRA_LANGUAGE, "vi-VN")
        }
        try {
            speechLauncher.launch(intent)
        } catch (_: Exception) {
            appendChat("System", "Thiết bị chưa hỗ trợ nhận diện giọng nói Google.")
        }
    }

    private fun sendMessage(text: String, mode: String) {
        savePrefs()
        appendChat("You", text)
        if (isPcConnected && webSocket != null) {
            val payload = JSONObject().apply {
                put("type", "user_message")
                put("text", text)
                put("mode", mode)
            }
            webSocket?.send(payload.toString())
            return
        }
        // Standalone fallback using Gemini API directly on Redmi Note 13 Pro 5G
        val apiKey = apiKeyInput.text.toString().trim()
        Thread {
            try {
                val reply = standaloneLlm.askGemini(apiKey, text)
                appendChat("J.A.R.V.I.S. (Standalone)", reply)
                runOnUiThread {
                    try {
                        tts?.speak(reply, TextToSpeech.QUEUE_FLUSH, null, "jarvis_reply")
                    } catch (_: Throwable) {
                    }
                }
            } catch (t: Throwable) {
                appendChat("Error", "${t.javaClass.simpleName}: ${t.message}")
            }
        }.start()
    }

    private fun connectWs(hostPort: String) {
        val req = Request.Builder().url("ws://$hostPort/ws/assistant").build()
        webSocket = client.newWebSocket(req, object : WebSocketListener() {
            override fun onOpen(ws: WebSocket, response: Response) {
                isPcConnected = true
                val reg = JSONObject().apply {
                    put("type", "register_companion")
                    put("client_id", "redmi-note-13-pro-5g")
                    put("device_model", android.os.Build.MODEL)
                    put("capabilities", JSONArray(listOf("ir_blaster", "camera", "audio")))
                }
                ws.send(reg.toString())
                runOnUiThread { statusView.text = "Connected to PC ($hostPort)" }
            }

            override fun onMessage(ws: WebSocket, text: String) {
                val msg = JSONObject(text)
                when (msg.optString("type")) {
                    "transcript" -> if (msg.optString("role") == "assistant") {
                        val reply = msg.optString("text")
                        appendChat("J.A.R.V.I.S. (PC)", reply)
                        tts?.speak(reply, TextToSpeech.QUEUE_FLUSH, null, "jarvis_pc")
                    }
                    "ir_transmit" -> {
                        val cmdId = msg.optString("command_id")
                        val freq = msg.optInt("frequency_hz", 38000)
                        val arr = msg.optJSONArray("pattern") ?: JSONArray()
                        val pattern = IntArray(arr.length()) { idx -> arr.getInt(idx) }
                        val ok = transmitIr(freq, pattern)
                        ws.send(
                            JSONObject().apply {
                                put("type", "ir_result")
                                put("command_id", cmdId)
                                put("success", ok)
                            }.toString()
                        )
                    }
                }
            }

            override fun onClosed(ws: WebSocket, code: Int, reason: String) {
                isPcConnected = false
                runOnUiThread { statusView.text = "PC Disconnected - Standalone Mode" }
            }

            override fun onFailure(ws: WebSocket, t: Throwable, response: Response?) {
                isPcConnected = false
                runOnUiThread { statusView.text = "PC Offline - Standalone Mode" }
            }
        })
    }

    private fun transmitIr(freqHz: Int, pattern: IntArray): Boolean {
        val ir = irManager ?: return false
        if (!ir.hasIrEmitter() || pattern.isEmpty()) return false
        return try {
            ir.transmit(freqHz, pattern)
            true
        } catch (_: Exception) {
            false
        }
    }

    private fun checkOta(manifestUrl: String) {
        Thread {
            val updater = OtaUpdater(this)
            val manifest = updater.fetchManifest(manifestUrl)
            runOnUiThread {
                statusView.text = if (manifest != null) {
                    "Latest OTA: v${manifest.versionName} (code ${manifest.versionCode})"
                } else {
                    "OTA check failed"
                }
            }
        }.start()
    }

    override fun onDestroy() {
        tts?.shutdown()
        super.onDestroy()
    }
}
