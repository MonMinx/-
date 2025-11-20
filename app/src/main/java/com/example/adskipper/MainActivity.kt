package com.example.adskipper

import android.accessibilityservice.AccessibilityServiceInfo
import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.provider.Settings
import android.view.accessibility.AccessibilityManager
import android.widget.Button
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import java.util.concurrent.Executors

class MainActivity : AppCompatActivity() {

    private lateinit var tvStatus: TextView
    private lateinit var btnEnableRoot: Button
    private lateinit var btnEnableManual: Button

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        tvStatus = findViewById(R.id.tvStatus)
        btnEnableRoot = findViewById(R.id.btnEnableRoot)
        btnEnableManual = findViewById(R.id.btnEnableManual)

        btnEnableRoot.setOnClickListener {
            enableServiceViaRoot()
        }

        btnEnableManual.setOnClickListener {
            val intent = Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)
            startActivity(intent)
        }
    }

    override fun onResume() {
        super.onResume()
        updateStatus()
    }

    private fun updateStatus() {
        if (isServiceEnabled()) {
            tvStatus.text = getString(R.string.service_enabled)
            btnEnableRoot.isEnabled = false
            btnEnableManual.isEnabled = false
        } else {
            tvStatus.text = getString(R.string.service_disabled)
            btnEnableRoot.isEnabled = true
            btnEnableManual.isEnabled = true
        }
    }

    private fun isServiceEnabled(): Boolean {
        val am = getSystemService(Context.ACCESSIBILITY_SERVICE) as AccessibilityManager
        val enabledServices = am.getEnabledAccessibilityServiceList(AccessibilityServiceInfo.FEEDBACK_ALL_MASK)
        for (service in enabledServices) {
            if (service.resolveInfo.serviceInfo.packageName == packageName &&
                service.resolveInfo.serviceInfo.name == MyAccessibilityService::class.java.name
            ) {
                return true
            }
        }
        // Fallback check using Settings Secure string just in case
        val expectedServiceName = "$packageName/${MyAccessibilityService::class.java.name}"
        val settingValue = Settings.Secure.getString(
            contentResolver,
            Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES
        )
        return settingValue?.contains(expectedServiceName) == true
    }

    private fun enableServiceViaRoot() {
        val executor = Executors.newSingleThreadExecutor()
        executor.execute {
            // We need to use the full component name
            val serviceName = MyAccessibilityService::class.java.name // com.example.adskipper.MyAccessibilityService

            // Get current enabled services
            val currentServices = Settings.Secure.getString(contentResolver, Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES) ?: ""

            val success = RootUtils.enableAccessibilityServiceSafely(packageName, serviceName, currentServices)

            runOnUiThread {
                if (success) {
                    Toast.makeText(this, R.string.root_success, Toast.LENGTH_SHORT).show()
                    updateStatus() // It might take a moment to reflect
                    // Retry update after a delay
                    tvStatus.postDelayed({ updateStatus() }, 1000)
                } else {
                    Toast.makeText(this, R.string.root_failed, Toast.LENGTH_SHORT).show()
                }
            }
        }
    }
}
