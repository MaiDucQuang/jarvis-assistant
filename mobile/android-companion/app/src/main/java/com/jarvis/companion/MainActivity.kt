package com.jarvis.companion

import android.content.Context
import android.hardware.ConsumerIrManager
import android.os.Bundle
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import org.json.JSONArray
import org.json.JSONObject

class MainActivity : AppCompatActivity() {
    private val client = OkHttpClient()
    private var webSocket: WebSocket? = null
    private var irManager: ConsumerIrManager? = null
    private lateinit var statusView: TextView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        irManager = getSystemService(Context.CONSUMER_IR_SERVICE) as? ConsumerIrManager

        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(36, 48, 36, 36)
        }
        val hostInput = EditText(this).apply {
            setText("192.168.1.100:8765")
            hint = "PC Host:Port"
        }
        statusView = TextView(this).apply {
            text = "J.A.R.V.I.S. Companion (IR available: ${irManager?.hasIrEmitter() == true})"
        }
        val connectBtn = Button(this).apply {
            text = "Connect to PC"
            setOnClickListener { connectWs(hostInput.text.toString().trim()) }
        }
        val otaBtn = Button(this).apply {
            text = "Check OTA Update"
            setOnClickListener { checkOta("http://${hostInput.text.toString().trim()}/api/mobile/ota/latest") }
        }
        root.addView(hostInput)
        root.addView(connectBtn)
        root.addView(otaBtn)
        root.addView(statusView)
        setContentView(root)
    }

    private fun connectWs(hostPort: String) {
        val req = Request.Builder().url("ws://$hostPort/ws/assistant").build()
        webSocket = client.newWebSocket(req, object : WebSocketListener() {
            override fun onOpen(ws: WebSocket, response: Response) {
                val reg = JSONObject().apply {
                    put("type", "register_companion")
                    put("client_id", "redmi-note-13-pro-5g")
                    put("device_model", android.os.Build.MODEL)
                    put("capabilities", JSONArray(listOf("ir_blaster", "camera", "audio")))
                }
                ws.send(reg.toString())
                runOnUiThread { statusView.text = "Connected to J.A.R.V.I.S. ($hostPort)" }
            }

            override fun onMessage(ws: WebSocket, text: String) {
                val msg = JSONObject(text)
                if (msg.optString("type") == "ir_transmit") {
                    val cmdId = msg.optString("command_id")
                    val freq = msg.optInt("frequency_hz", 38000)
                    val arr = msg.optJSONArray("pattern") ?: JSONArray()
                    val pattern = IntArray(arr.length()) { idx -> arr.getInt(idx) }
                    val ok = transmitIr(freq, pattern)
                    val ack = JSONObject().apply {
                        put("type", "ir_result")
                        put("command_id", cmdId)
                        put("success", ok)
                    }
                    ws.send(ack.toString())
                }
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
}
