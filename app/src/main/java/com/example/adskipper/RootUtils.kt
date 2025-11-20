package com.example.adskipper

import android.provider.Settings
import android.util.Log
import java.io.DataOutputStream
import java.io.IOException

object RootUtils {
    private const val TAG = "RootUtils"

    /**
     * Executes a command with root privileges.
     */
    fun execRootCmd(cmd: String): Boolean {
        var outputStream: DataOutputStream? = null
        try {
            val process = Runtime.getRuntime().exec("su")
            outputStream = DataOutputStream(process.outputStream)
            outputStream.writeBytes("$cmd\n")
            outputStream.writeBytes("exit\n")
            outputStream.flush()

            val exitValue = process.waitFor()
            if (exitValue == 0) {
                Log.d(TAG, "Root command executed successfully: $cmd")
                return true
            } else {
                Log.e(TAG, "Root command failed with exit value $exitValue: $cmd")
            }
        } catch (e: IOException) {
            Log.e(TAG, "Root command failed", e)
        } catch (e: InterruptedException) {
            Log.e(TAG, "Root command interrupted", e)
        } finally {
            try {
                outputStream?.close()
            } catch (e: IOException) {
                e.printStackTrace()
            }
        }
        return false
    }

    /**
     * Enables the accessibility service using root permissions safely.
     * Appends the new service to the existing list instead of overwriting.
     */
    fun enableAccessibilityServiceSafely(
        packageName: String,
        serviceClass: String,
        currentServices: String
    ): Boolean {
        val newServiceComponent = "$packageName/$serviceClass"

        val finalServicesString = if (currentServices.isEmpty()) {
            newServiceComponent
        } else if (!currentServices.contains(newServiceComponent)) {
            "$currentServices:$newServiceComponent" // Separator is usually ':'
        } else {
            currentServices
        }

        val cmdEnable = "settings put secure accessibility_enabled 1"
        val cmdServices = "settings put secure enabled_accessibility_services $finalServicesString"

        return execRootCmd(cmdEnable) && execRootCmd(cmdServices)
    }
}
