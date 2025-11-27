class SeasonManager {
    constructor() {
        this.canvas = document.getElementById('theme-canvas');
        if (!this.canvas) return;

        this.ctx = this.canvas.getContext('2d');
        this.particles = [];
        this.resize();
        window.addEventListener('resize', () => this.resize());

        this.season = this.detectSeason();
        this.initParticles();
        this.animate();
    }

    detectSeason() {
        // Lunar Calendar approximation or simple month
        const month = new Date().getMonth() + 1; // 1-12
        if (month >= 3 && month <= 5) return 'spring';
        if (month >= 6 && month <= 8) return 'summer';
        if (month >= 9 && month <= 11) return 'autumn';
        return 'winter';
    }

    resize() {
        this.canvas.width = window.innerWidth;
        this.canvas.height = window.innerHeight;
    }

    initParticles() {
        this.particles = [];
        const count = window.innerWidth < 768 ? 30 : 80;
        for(let i=0; i<count; i++) {
            this.particles.push({
                x: Math.random() * this.canvas.width,
                y: Math.random() * this.canvas.height,
                size: Math.random() * 3 + 1,
                speedY: Math.random() * 1 + 0.5,
                speedX: Math.random() * 1 - 0.5
            });
        }
    }

    animate() {
        this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);

        let fillStyle = 'rgba(0,0,0,0)';
        if (this.season === 'winter') fillStyle = 'rgba(255, 255, 255, 0.8)'; // Snow
        else if (this.season === 'autumn') fillStyle = 'rgba(255, 165, 0, 0.6)'; // Leaves
        else if (this.season === 'spring') fillStyle = 'rgba(255, 192, 203, 0.6)'; // Petals

        this.ctx.fillStyle = fillStyle;

        if (this.season !== 'summer') {
            this.particles.forEach(p => {
                p.y += p.speedY;
                p.x += p.speedX;

                if (p.y > this.canvas.height) p.y = 0;
                if (p.x > this.canvas.width) p.x = 0;
                if (p.x < 0) p.x = this.canvas.width;

                this.ctx.beginPath();
                this.ctx.arc(p.x, p.y, p.size, 0, Math.PI * 2);
                this.ctx.fill();
            });
        }

        requestAnimationFrame(() => this.animate());
    }
}

document.addEventListener('DOMContentLoaded', () => {
    new SeasonManager();
});
