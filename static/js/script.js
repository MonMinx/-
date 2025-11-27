// --- Season/Theme Engine ---
// (Class definition moved to theme.js to avoid duplication)

// --- Main Script ---
document.addEventListener('DOMContentLoaded', () => {
    // Instantiate Theme Engine
    if(typeof SeasonManager !== 'undefined') {
        new SeasonManager();
    }

    // Hamburger Toggle
    const hamburger = document.getElementById('hamburger-btn');
    const navLinks = document.getElementById('nav-links');

    if(hamburger) {
        hamburger.addEventListener('click', () => {
            navLinks.classList.toggle('active');
        });
    }

    // Chat Socket
    // Ensure socket.io is loaded
    if(typeof io !== 'undefined') {
        const socket = io();
        window.socket = socket; // Global access

        socket.on('message', (msg) => {
            const chatBox = document.getElementById('chat-messages');
            if(chatBox) {
                const div = document.createElement('div');
                div.className = 'chat-msg';
                div.innerHTML = `<strong>${msg.sender}:</strong> ${msg.content}`;
                chatBox.appendChild(div);
                chatBox.scrollTop = chatBox.scrollHeight;

                // Unread counter if widget closed
                const widget = document.getElementById('chat-widget');
                if(widget && widget.classList.contains('closed')) {
                    const badge = document.getElementById('unread-count');
                    badge.innerText = parseInt(badge.innerText) + 1;
                    badge.style.display = 'inline-block';
                }
            }
        });
    } else {
        console.warn('Socket.IO not loaded. Chat features disabled.');
    }
});

function toggleChat() {
    const widget = document.getElementById('chat-widget');
    if(widget) {
        widget.classList.toggle('closed');
        if(!widget.classList.contains('closed')) {
            const badge = document.getElementById('unread-count');
            if(badge) {
                badge.innerText = '0';
                badge.style.display = 'none';
            }
        }
    }
}

function sendMessage() {
    if(!window.socket) return;
    const input = document.getElementById('chat-input');
    const msg = input.value.trim();
    if(msg) {
        window.socket.emit('send_message', {msg: msg});
        input.value = '';
    }
}

/**
 * Process Image: Auto Center Crop (if avatar) & Compress
 * @param {File} file - The uploaded file
 * @param {string} type - 'avatar' or 'portfolio'
 * @returns {Promise<File>}
 */
async function processImage(file, type = 'portfolio') {
    // Limits
    const MAX_WIDTH = 1080;
    const MAX_HEIGHT = 1920;

    // Bypass small files if not cropping
    if (type !== 'avatar' && file.size < 1024 * 1024) return file;

    return new Promise((resolve, reject) => {
        const img = new Image();
        const url = URL.createObjectURL(file);

        img.onload = () => {
            URL.revokeObjectURL(url);

            const canvas = document.createElement('canvas');
            const ctx = canvas.getContext('2d');

            let width = img.width;
            let height = img.height;
            let sx = 0, sy = 0, sWidth = width, sHeight = height;

            // 1. Calculate Crop/Resize Dimensions
            if (type === 'avatar') {
                // Auto Center Crop (1:1)
                const minDim = Math.min(width, height);
                sx = (width - minDim) / 2;
                sy = (height - minDim) / 2;
                sWidth = minDim;
                sHeight = minDim;

                // Resize target
                width = Math.min(minDim, 500); // 500x500 max for avatar
                height = width;
            } else {
                // Portfolio: Standard Compression (Maintain Aspect Ratio)
                if (width > height) {
                    if (width > MAX_WIDTH) {
                        height *= MAX_WIDTH / width;
                        width = MAX_WIDTH;
                    }
                } else {
                    if (height > MAX_HEIGHT) {
                        width *= MAX_HEIGHT / height;
                        height = MAX_HEIGHT;
                    }
                }
            }

            // 2. Draw
            canvas.width = width;
            canvas.height = height;

            // ctx.drawImage(image, sx, sy, sWidth, sHeight, dx, dy, dWidth, dHeight)
            ctx.drawImage(img, sx, sy, sWidth, sHeight, 0, 0, width, height);

            // 3. Export
            canvas.toBlob((blob) => {
                if(blob) {
                    const newFile = new File([blob], file.name, {
                        type: 'image/jpeg',
                        lastModified: Date.now()
                    });
                    resolve(newFile);
                } else {
                    reject(new Error('Canvas to Blob failed'));
                }
            }, 'image/jpeg', 0.85); // 85% quality
        };

        img.onerror = reject;
        img.src = url;
    });
}
