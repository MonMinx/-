package com.example.adskipper

import android.accessibilityservice.AccessibilityService
import android.util.Log
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo

class MyAccessibilityService : AccessibilityService() {

    companion object {
        private const val TAG = "AdSkipperService"
        // Keywords to search for
        private val SKIP_KEYWORDS = listOf("跳过", "Skip", "关闭", "Close", "Dismiss", "No thanks")
    }

    override fun onServiceConnected() {
        super.onServiceConnected()
        Log.d(TAG, "Service Connected")
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        val rootNode = rootInActiveWindow ?: return
        try {
            findAndClickSkip(rootNode)
        } finally {
            // Recycled in the finally block to ensure it's always called
            // However, findAndClickSkip might recycle it if it treats it as a child of something?
            // No, findAndClickSkip doesn't recycle the node passed to it unless it's a child loop.
            // Wait, typically we should be careful.
            // If findAndClickSkip calls recycle on 'node', then we shouldn't do it here.
            // My logic below in findAndClickSkip recursively calls itself.
            // Let's adjust the logic to be safer.
            // Actually, standard practice: Caller owns the node.
            // rootInActiveWindow returns a new node. We own it.
            // We pass it to findAndClickSkip.
            // After findAndClickSkip returns, we recycle it.
            rootNode.recycle()
        }
    }

    private fun findAndClickSkip(node: AccessibilityNodeInfo) {
        // 1. Check if the current node matches keywords
        if (shouldClick(node)) {
            val clicked = node.performAction(AccessibilityNodeInfo.ACTION_CLICK)
            if (clicked) {
                Log.i(TAG, "Clicked skip button: ${node.text ?: node.contentDescription}")
                return
            }

            // Try clicking parent if the text node itself is not clickable but parent is
            var currentParent = node.parent
            while (currentParent != null) {
                if (currentParent.isClickable) {
                    val parentClicked = currentParent.performAction(AccessibilityNodeInfo.ACTION_CLICK)
                    if (parentClicked) {
                        Log.i(TAG, "Clicked parent of skip button: ${node.text}")
                        // Important: Recycle the currentParent before returning
                        currentParent.recycle()
                        return
                    }
                }
                // Move up the tree
                val nextParent = currentParent.parent
                currentParent.recycle() // Recycle the node we are done with
                currentParent = nextParent
            }
        }

        // 2. Recursively check children
        for (i in 0 until node.childCount) {
            val child = node.getChild(i)
            if (child != null) {
                findAndClickSkip(child)
                // Recycle child after we are done searching it
                child.recycle()
            }
        }
    }

    private fun shouldClick(node: AccessibilityNodeInfo): Boolean {
        val text = node.text?.toString()
        val description = node.contentDescription?.toString()
        // Combine checking text and contentDescription
        val nodeContent = (text ?: "") + (description ?: "")

        if (nodeContent.isBlank()) return false

        for (keyword in SKIP_KEYWORDS) {
            // Use containsIgnoreCase for broader matching
            if (nodeContent.contains(keyword, ignoreCase = true)) {
                // Filter out long text that happens to contain the word (e.g. "Skip this video to watch...")
                // Usually skip buttons are short.
                if (nodeContent.length < 15) {
                    return true
                }
            }
        }
        return false
    }

    override fun onInterrupt() {
        Log.d(TAG, "Service Interrupted")
    }
}
