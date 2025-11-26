// Placeholder for theme.js
class SeasonManager {
    constructor(canvasId) {
        this.canvas = document.getElementById(canvasId);
        if (!this.canvas) {
            console.error("Theme canvas not found!");
            return;
        }
        this.ctx = this.canvas.getContext('2d');
        this.particles = [];
        this.currentTheme = 'none';
        this.resizeCanvas();
        window.addEventListener('resize', () => this.resizeCanvas());
    }

    resizeCanvas() {
        this.canvas.width = window.innerWidth;
        this.canvas.height = window.innerHeight;
    }

    startTheme(theme) {
        this.currentTheme = theme;
        this.particles = [];
        if (theme === 'snow') {
            this.createSnowflakes();
        }
        this.animate();
    }

    stopTheme() {
        this.currentTheme = 'none';
    }

    createSnowflakes() {
        const particleCount = 200;
        for (let i = 0; i < particleCount; i++) {
            this.particles.push({
                x: Math.random() * this.canvas.width,
                y: Math.random() * this.canvas.height,
                radius: Math.random() * 4 + 1,
                density: Math.random() * particleCount
            });
        }
    }

    drawSnow() {
        this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
        this.ctx.fillStyle = "rgba(255, 255, 255, 0.8)";
        this.ctx.beginPath();
        for (let i = 0; i < this.particles.length; i++) {
            const p = this.particles[i];
            this.ctx.moveTo(p.x, p.y);
            this.ctx.arc(p.x, p.y, p.radius, 0, Math.PI * 2, true);
        }
        this.ctx.fill();
        this.updateSnow();
    }

    updateSnow() {
        for (let i = 0; i < this.particles.length; i++) {
            const p = this.particles[i];
            p.y += Math.cos(p.density) + 1 + p.radius / 2;
            p.x += Math.sin(p.density) * 2;

            if (p.x > this.canvas.width + 5 || p.x < -5 || p.y > this.canvas.height) {
                if (i % 3 > 0) { // 66% of particles come from top
                    this.particles[i] = { x: Math.random() * this.canvas.width, y: -10, radius: p.radius, density: p.density };
                } else {
                    // Enter from side
                    if (Math.sin(p.density) > 0) {
                        this.particles[i] = { x: -5, y: Math.random() * this.canvas.height, radius: p.radius, density: p.density };
                    } else {
                        this.particles[i] = { x: this.canvas.width + 5, y: Math.random() * this.canvas.height, radius: p.radius, density: p.density };
                    }
                }
            }
        }
    }

    animate() {
        if (this.currentTheme === 'none') {
            this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
            return;
        }

        if (this.currentTheme === 'snow') {
            this.drawSnow();
        }

        requestAnimationFrame(() => this.animate());
    }
}

// Init theme engine
document.addEventListener('DOMContentLoaded', () => {
    const seasonManager = new SeasonManager('theme-canvas');

    // This is a simplified lunar check. A real one would need a library.
    const month = new Date().getMonth() + 1;
    if (month === 12 || month === 1 || month === 2) { // Dec, Jan, Feb
        seasonManager.startTheme('snow');
    }
});
