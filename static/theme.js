class SeasonManager {
    constructor() {
        this.canvas = null;
        this.ctx = null;
        this.particles = [];
        this.animationFrame = null;
        this.activeTheme = 'default';
    }

    init() {
        // Create Canvas
        this.canvas = document.createElement('canvas');
        this.canvas.style.position = 'fixed';
        this.canvas.style.top = '0';
        this.canvas.style.left = '0';
        this.canvas.style.width = '100%';
        this.canvas.style.height = '100%';
        this.canvas.style.pointerEvents = 'none'; // Click-through
        this.canvas.style.zIndex = '9999';
        this.canvas.id = 'theme-canvas';
        document.body.appendChild(this.canvas);

        this.ctx = this.canvas.getContext('2d');
        this.resize();
        window.addEventListener('resize', () => this.resize());
    }

    resize() {
        if(this.canvas) {
            this.canvas.width = window.innerWidth;
            this.canvas.height = window.innerHeight;
        }
    }

    setTheme(mode) {
        // mode: 'auto', 'spring', 'summer', 'autumn', 'winter', 'christmas', 'cny', 'halloween'
        let theme = mode;
        if (theme === 'auto' || !theme) {
            theme = this.detectSeason();
        }

        if (this.activeTheme === theme) return;

        // Cleanup old theme
        document.body.classList.remove(`theme-${this.activeTheme}`);
        this.stopParticles();

        // Apply new theme
        this.activeTheme = theme;
        if(theme !== 'default') {
            document.body.classList.add(`theme-${theme}`);
            this.startParticles(theme);
        }
        console.log(`Theme set to: ${theme}`);
    }

    detectSeason() {
        const d = new Date();
        const month = d.getMonth() + 1;
        const day = d.getDate();

        // Fixed Holidays
        if (month === 12 && day >= 20) return 'christmas';
        if (month === 1 || (month === 2 && day <= 15)) return 'cny'; // Approximate Chinese New Year
        if (month === 10 && day >= 25) return 'halloween';

        // Seasons (Northern Hemisphere)
        if (month >= 3 && month <= 5) return 'spring';
        if (month >= 6 && month <= 8) return 'summer';
        if (month >= 9 && month <= 11) return 'autumn';
        return 'winter';
    }

    startParticles(theme) {
        let config = this.getParticleConfig(theme);
        if (!config) return;

        this.particles = [];
        for (let i = 0; i < config.count; i++) {
            this.particles.push(this.createParticle(config));
        }

        const loop = () => {
            this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
            this.particles.forEach(p => {
                p.y += p.speedY;
                p.x += p.speedX;

                // Reset if out of bounds
                if (p.y > this.canvas.height) p.y = -10;
                if (p.x > this.canvas.width) p.x = 0;
                if (p.x < -10) p.x = this.canvas.width;

                this.drawParticle(p, config.type);
            });
            this.animationFrame = requestAnimationFrame(loop);
        };
        loop();
    }

    stopParticles() {
        if (this.animationFrame) cancelAnimationFrame(this.animationFrame);
        if (this.ctx) this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
        this.particles = [];
    }

    getParticleConfig(theme) {
        switch(theme) {
            case 'christmas': return { type: 'snow', count: 100, colors: ['#fff'] };
            case 'winter': return { type: 'snow', count: 50, colors: ['#fff'] };
            case 'cny': return { type: 'red_envelope', count: 20, colors: ['#d42f2f', '#ffd700'] };
            case 'spring': return { type: 'sakura', count: 40, colors: ['#ffb7c5', '#ffc0cb'] };
            case 'autumn': return { type: 'leaf', count: 30, colors: ['#d35400', '#e67e22', '#f1c40f'] };
            case 'halloween': return { type: 'ghost', count: 15, colors: ['rgba(255,255,255,0.5)'] };
            default: return null;
        }
    }

    createParticle(config) {
        return {
            x: Math.random() * this.canvas.width,
            y: Math.random() * this.canvas.height,
            size: Math.random() * 5 + 2,
            speedY: Math.random() * 2 + 1,
            speedX: Math.random() * 2 - 1,
            color: config.colors[Math.floor(Math.random() * config.colors.length)],
            rotation: Math.random() * 360
        };
    }

    drawParticle(p, type) {
        this.ctx.fillStyle = p.color;
        this.ctx.beginPath();

        if (type === 'snow') {
            this.ctx.arc(p.x, p.y, p.size, 0, Math.PI * 2);
            this.ctx.fill();
        } else if (type === 'sakura' || type === 'leaf') {
            // Simple petal shape
            this.ctx.save();
            this.ctx.translate(p.x, p.y);
            this.ctx.rotate(p.rotation * Math.PI / 180);
            this.ctx.ellipse(0, 0, p.size, p.size/2, 0, 0, Math.PI*2);
            this.ctx.fill();
            this.ctx.restore();
            p.rotation += 1;
        } else if (type === 'red_envelope') {
            // Rectangle
            this.ctx.fillRect(p.x, p.y, p.size*2, p.size*3);
        }
    }
}

const themeManager = new SeasonManager();
// Will be initialized by script.js after loading content settings
