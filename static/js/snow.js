// Bright, crisp ambient drifting snow / starlight particle layer (Antigravity aesthetic)

export function initSnow(canvas) {
  if (!canvas) return { toggle: () => false, isEnabled: () => false };
  const ctx = canvas.getContext('2d');
  let w = 0;
  let h = 0;
  let rafId = null;
  let enabled = localStorage.getItem('flowpulse_snow') !== 'off';
  const count = Math.min(96, Math.max(52, Math.floor(window.innerWidth / 16)));
  const flakes = [];

  function resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    w = window.innerWidth;
    h = window.innerHeight;
    canvas.width = w * dpr;
    canvas.height = h * dpr;
    canvas.style.width = `${w}px`;
    canvas.style.height = `${h}px`;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function seed() {
    flakes.length = 0;
    for (let i = 0; i < count; i++) {
      const hero = Math.random() < 0.28; // brighter highlighted flakes
      flakes.push({
        x: Math.random() * (w || 1200),
        y: Math.random() * (h || 800),
        r: hero ? Math.random() * 1.4 + 1.5 : Math.random() * 1.1 + 0.65,
        vy: Math.random() * 0.48 + 0.16,
        vx: (Math.random() - 0.5) * 0.24,
        phase: Math.random() * Math.PI * 2,
        phaseSpeed: Math.random() * 0.018 + 0.006,
        alpha: hero ? Math.random() * 0.25 + 0.62 : Math.random() * 0.28 + 0.28,
        hero,
      });
    }
  }

  function step() {
    if (!enabled) {
      ctx.clearRect(0, 0, w, h);
      rafId = null;
      return;
    }
    ctx.clearRect(0, 0, w, h);
    for (const f of flakes) {
      f.phase += f.phaseSpeed;
      f.y += f.vy;
      f.x += f.vx + Math.sin(f.phase) * 0.22;
      if (f.y > h + 8) {
        f.y = -8;
        f.x = Math.random() * w;
      }
      if (f.x > w + 8) f.x = -8;
      if (f.x < -8) f.x = w + 8;

      const a = Math.min(0.95, f.alpha * (0.78 + 0.28 * Math.sin(f.phase * 1.5)));
      ctx.save();
      if (f.hero) {
        ctx.shadowColor = 'rgba(255, 255, 255, 0.85)';
        ctx.shadowBlur = 7;
      }
      ctx.beginPath();
      ctx.arc(f.x, f.y, f.r, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(255, 255, 255, ${a.toFixed(3)})`;
      ctx.fill();
      ctx.restore();
    }
    rafId = requestAnimationFrame(step);
  }

  resize();
  seed();
  window.addEventListener('resize', resize);
  if (enabled) step();

  return {
    isEnabled: () => enabled,
    toggle() {
      enabled = !enabled;
      localStorage.setItem('flowpulse_snow', enabled ? 'on' : 'off');
      if (enabled && !rafId) step();
      else if (!enabled) ctx.clearRect(0, 0, w, h);
      return enabled;
    },
  };
}
