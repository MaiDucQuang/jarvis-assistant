package com.jarvis.companion

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.hardware.ConsumerIrManager
import android.os.Bundle
import android.speech.RecognizerIntent
import android.speech.tts.TextToSpeech
import android.text.InputType
import android.view.Gravity
import android.view.View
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
    private lateinit var statusBadge: TextView
    private lateinit var settingsPanel: LinearLayout
    private lateinit var chatContainer: LinearLayout
    private lateinit var scrollView: ScrollView

    private val bgColor = Color.parseColor("#070B14")
    private val cardColor = Color.parseColor("#0D1626")
    private val cyanColor = Color.parseColor("#00E5FF")
    private val userBubbleColor = Color.parseColor("#0B2A4A")
    private val aiBubbleColor = Color.parseColor("#111D33")
    private val textColor = Color.parseColor("#E6F4FF")
    private val mutedColor = Color.parseColor("#88A9C9")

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
        supportActionBar?.hide()
        irManager = getSystemService(Context.CONSUMER_IR_SERVICE) as? ConsumerIrManager
        tts = TextToSpeech(this, this)

        val prefs = getSharedPreferences("jarvis_prefs", Context.MODE_PRIVATE)
        val savedHost = prefs.getString("pc_host", "192.168.1.100:8765").orEmpty()
        val savedKey = prefs.getString("gemini_api_key", "").orEmpty()

        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(bgColor)
            setPadding(28, 42, 28, 24)
        }

        // --- Header Bar ---
        val header = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            background = roundedBox(cardColor, cyanColor, 24f, 2)
            setPadding(28, 20, 20, 20)
        }
        val title = TextView(this).apply {
            text = "J.A.R.V.I.S."
            setTextColor(cyanColor)
            textSize = 18f
            typeface = Typeface.DEFAULT_BOLD
            letterSpacing = 0.18f
            layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f)
        }
        statusBadge = TextView(this).apply {
            textSize = 11f
            setPadding(18, 8, 18, 8)
            typeface = Typeface.DEFAULT_BOLD
        }
        val settingsBtn = Button(this).apply {
            text = "⚙"
            textSize = 16f
            setTextColor(cyanColor)
            background = roundedBox(Color.TRANSPARENT, cyanColor, 18f, 2)
            setPadding(22, 6, 22, 6)
            val lp = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            ).apply { leftMargin = 16 }
            layoutParams = lp
            setOnClickListener {
                settingsPanel.visibility =
                    if (settingsPanel.visibility == View.VISIBLE) View.GONE else View.VISIBLE
            }
        }
        header.addView(title)
        header.addView(statusBadge)
        header.addView(settingsBtn)

        // --- Collapsible Settings Card ---
        settingsPanel = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = roundedBox(cardColor, Color.parseColor("#1D3557"), 24f, 2)
            setPadding(24, 20, 24, 20)
            val lp = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            ).apply { topMargin = 16 }
            layoutParams = lp
            visibility = if (savedKey.isBlank()) View.VISIBLE else View.GONE
        }

        val pcLabel = makeLabel("PC Server (Wi-Fi LAN)")
        hostInput = makeInput(savedHost, "Ví dụ: 192.168.1.100:8765")
        val keyLabel = makeLabel("Gemini API Key (Chế độ độc lập không cần PC)")
        apiKeyInput = makeInput(savedKey, "Dán AIza... từ aistudio.google.com").apply {
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
        }

        val actionRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            val lp = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            ).apply { topMargin = 14 }
            layoutParams = lp
        }
        val connectBtn = makeAccentButton("Connect PC") {
            savePrefs()
            connectWs(hostInput.text.toString().trim())
        }
        val saveKeyBtn = makeSecondaryButton("Save Key") {
            savePrefs()
            updateStatusBadge()
            settingsPanel.visibility = View.GONE
            appendBubble("System", "Đã lưu Gemini API Key. Bạn có thể chat/nói chuyện ngay mà không cần PC!", isUser = false)
        }
        val otaBtn = makeSecondaryButton("Check OTA") {
            savePrefs()
            checkOta("http://${hostInput.text.toString().trim()}/api/mobile/ota/latest")
        }
        actionRow.addView(connectBtn)
        actionRow.addView(saveKeyBtn)
        actionRow.addView(otaBtn)

        settingsPanel.addView(pcLabel)
        settingsPanel.addView(hostInput)
        settingsPanel.addView(keyLabel)
        settingsPanel.addView(apiKeyInput)
        settingsPanel.addView(actionRow)

        // --- Chat Transcript ---
        chatContainer = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(4, 16, 4, 16)
        }
        scrollView = ScrollView(this).apply {
            addView(chatContainer)
            layoutParams = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                0,
                1f
            ).apply { topMargin = 12; bottomMargin = 12 }
        }

        // --- Bottom Input Bar ---
        val bottomBar = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            background = roundedBox(cardColor, Color.parseColor("#1D3557"), 28f, 2)
            setPadding(18, 10, 14, 10)
        }
        chatInput = EditText(this).apply {
            hint = "Hỏi J.A.R.V.I.S..."
            setHintTextColor(mutedColor)
            setTextColor(textColor)
            background = null
            textSize = 15f
            layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f)
        }
        val micBtn = makeSecondaryButton("Mic") { startVoiceInput() }
        val sendBtn = makeAccentButton("Send") {
            val txt = chatInput.text.toString().trim()
            if (txt.isNotEmpty()) {
                chatInput.setText("")
                sendMessage(txt, mode = "text")
            }
        }
        bottomBar.addView(chatInput)
        bottomBar.addView(micBtn)
        bottomBar.addView(sendBtn)

        root.addView(header)
        root.addView(settingsPanel)
        root.addView(scrollView)
        root.addView(bottomBar)
        setContentView(root)

        updateStatusBadge()
        if (savedKey.isBlank()) {
            appendBubble(
                "J.A.R.V.I.S.",
                "Chào bạn! Hiện máy chưa kết nối PC và chưa có Gemini API Key.\n" +
                    "• Để dùng ngay không cần PC: dán Gemini API Key (tạo miễn phí tại aistudio.google.com) vào ô trên rồi bấm Save Key.\n" +
                    "• Hoặc nhập IP PC cùng Wi-Fi rồi bấm Connect PC.",
                isUser = false
            )
        } else {
            appendBubble("J.A.R.V.I.S.", "Hệ thống đã sẵn sàng ở chế độ Standalone. Tôi có thể giúp gì cho bạn?", isUser = false)
        }
    }

    private fun roundedBox(fill: Int, stroke: Int, radius: Float, strokeWidth: Int = 2): GradientDrawable {
        return GradientDrawable().apply {
            setColor(fill)
            cornerRadius = radius
            setStroke(strokeWidth, stroke)
        }
    }

    private fun makeLabel(textValue: String): TextView {
        return TextView(this).apply {
            text = textValue
            setTextColor(mutedColor)
            textSize = 12f
            setPadding(0, 10, 0, 4)
        }
    }

    private fun makeInput(initial: String, hintText: String): EditText {
        return EditText(this).apply {
            setText(initial)
            hint = hintText
            setHintTextColor(Color.parseColor("#557090"))
            setTextColor(textColor)
            textSize = 14f
            background = roundedBox(bgColor, Color.parseColor("#243B55"), 16f, 2)
            setPadding(20, 16, 20, 16)
        }
    }

    private fun makeAccentButton(label: String, onClick: () -> Unit): Button {
        return Button(this).apply {
            text = label
            setTextColor(bgColor)
            textSize = 13f
            typeface = Typeface.DEFAULT_BOLD
            background = roundedBox(cyanColor, cyanColor, 18f, 0)
            setPadding(24, 12, 24, 12)
            layoutParams = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            ).apply { leftMargin = 8 }
            setOnClickListener { onClick() }
        }
    }

    private fun makeSecondaryButton(label: String, onClick: () -> Unit): Button {
        return Button(this).apply {
            text = label
            setTextColor(cyanColor)
            textSize = 13f
            background = roundedBox(Color.TRANSPARENT, Color.parseColor("#2A4A6F"), 18f, 2)
            setPadding(20, 12, 20, 12)
            layoutParams = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            ).apply { leftMargin = 8 }
            setOnClickListener { onClick() }
        }
    }

    private fun updateStatusBadge() {
        runOnUiThread {
            val hasKey = apiKeyInput.text.toString().trim().isNotBlank()
            when {
                isPcConnected -> {
                    statusBadge.text = "PC ONLINE"
                    statusBadge.setTextColor(Color.parseColor("#00FF9D"))
                    statusBadge.background = roundedBox(Color.parseColor("#0B2E22"), Color.parseColor("#00FF9D"), 14f, 2)
                }
                hasKey -> {
                    statusBadge.text = "STANDALONE"
                    statusBadge.setTextColor(cyanColor)
                    statusBadge.background = roundedBox(Color.parseColor("#0A2538"), cyanColor, 14f, 2)
                }
                else -> {
                    statusBadge.text = "SETUP NEEDED"
                    statusBadge.setTextColor(Color.parseColor("#FFB703"))
                    statusBadge.background = roundedBox(Color.parseColor("#2E2308"), Color.parseColor("#FFB703"), 14f, 2)
                }
            }
        }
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

    private fun appendBubble(sender: String, text: String, isUser: Boolean) {
        runOnUiThread {
            val wrapper = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                gravity = if (isUser) Gravity.END else Gravity.START
                setPadding(0, 6, 0, 6)
            }
            val bubble = TextView(this).apply {
                this.text = "$sender\n$text"
                setTextColor(textColor)
                textSize = 14.5f
                background = roundedBox(
                    if (isUser) userBubbleColor else aiBubbleColor,
                    if (isUser) Color.parseColor("#1E5AA8") else Color.parseColor("#163859"),
                    22f,
                    2
                )
                setPadding(24, 16, 24, 16)
                maxWidth = (resources.displayMetrics.widthPixels * 0.82).toInt()
            }
            wrapper.addView(bubble)
            chatContainer.addView(wrapper)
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
            appendBubble("System", "Thiết bị chưa hỗ trợ nhận diện giọng nói Google.", isUser = false)
        }
    }

    private fun sendMessage(text: String, mode: String) {
        savePrefs()
        appendBubble("You", text, isUser = true)
        if (isPcConnected && webSocket != null) {
            val payload = JSONObject().apply {
                put("type", "user_message")
                put("text", text)
                put("mode", mode)
            }
            webSocket?.send(payload.toString())
            return
        }
        val apiKey = apiKeyInput.text.toString().trim()
        Thread {
            try {
                val reply = standaloneLlm.askGemini(apiKey, text)
                appendBubble("J.A.R.V.I.S.", reply, isUser = false)
                runOnUiThread {
                    try {
                        tts?.speak(reply, TextToSpeech.QUEUE_FLUSH, null, "jarvis_reply")
                    } catch (_: Throwable) {
                    }
                }
            } catch (t: Throwable) {
                appendBubble("Error", "${t.javaClass.simpleName}: ${t.message}", isUser = false)
            }
        }.start()
    }

    private fun connectWs(hostPort: String) {
        if (hostPort.isBlank()) {
            appendBubble("System", "Vui lòng nhập IP:Port của PC trước khi kết nối.", isUser = false)
            return
        }
        val req = try {
            Request.Builder().url("ws://$hostPort/ws/assistant").build()
        } catch (e: Exception) {
            appendBubble("System", "Địa chỉ PC không hợp lệ: ${e.message}", isUser = false)
            return
        }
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
                updateStatusBadge()
                appendBubble("System", "Đã kết nối tới PC ($hostPort).", isUser = false)
            }

            override fun onMessage(ws: WebSocket, text: String) {
                val msg = JSONObject(text)
                when (msg.optString("type")) {
                    "transcript" -> if (msg.optString("role") == "assistant") {
                        val reply = msg.optString("text")
                        appendBubble("J.A.R.V.I.S. (PC)", reply, isUser = false)
                        runOnUiThread {
                            try {
                                tts?.speak(reply, TextToSpeech.QUEUE_FLUSH, null, "jarvis_pc")
                            } catch (_: Throwable) {
                            }
                        }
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
                updateStatusBadge()
            }

            override fun onFailure(ws: WebSocket, t: Throwable, response: Response?) {
                isPcConnected = false
                updateStatusBadge()
                appendBubble("System", "Không kết nối được PC ($hostPort). Đang dùng chế độ Standalone.", isUser = false)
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
            appendBubble(
                "OTA",
                if (manifest != null) "Bản mới nhất: v${manifest.versionName} (code ${manifest.versionCode})"
                else "Không kiểm tra được OTA (cần kết nối PC hoặc mạng).",
                isUser = false
            )
        }.start()
    }

    override fun onDestroy() {
        tts?.shutdown()
        super.onDestroy()
    }
}
