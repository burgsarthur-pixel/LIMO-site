(() => {
  const root = document.documentElement;
  const progress = document.querySelector('.reading-progress');
  const motionPreference = window.matchMedia('(prefers-reduced-motion: reduce)');

  // Progressive enhancement: nothing is hidden unless observation is available.
  if ('IntersectionObserver' in window && !motionPreference.matches) {
    const revealTargets = document.querySelectorAll(
      '.hero-copy, .hero-art, .copy, .scene-window, .end-inner, footer'
    );
    const revealObserver = new IntersectionObserver((entries, observer) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add('is-visible');
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.12, rootMargin: '0px 0px -6% 0px' });

    revealTargets.forEach((target) => {
      target.classList.add('reveal');
      revealObserver.observe(target);
    });
    root.classList.add('motion-enhanced');
  }

  // A lightweight reading indicator, updated at most once per animation frame.
  if (progress) {
    let queued = false;
    const updateProgress = () => {
      const scrollable = document.documentElement.scrollHeight - window.innerHeight;
      const percentage = scrollable > 0
        ? Math.min(100, Math.max(0, Math.round((window.scrollY / scrollable) * 100)))
        : 0;
      progress.setAttribute('aria-valuenow', String(percentage));
      progress.style.setProperty('--reading-progress', `${percentage / 100}`);
      queued = false;
    };
    const requestUpdate = () => {
      if (!queued) {
        queued = true;
        window.requestAnimationFrame(updateProgress);
      }
    };
    window.addEventListener('scroll', requestUpdate, { passive: true });
    window.addEventListener('resize', requestUpdate, { passive: true });
    window.addEventListener('pageshow', requestUpdate);
    updateProgress();
  }

  // Keep the focus cue aligned with the user's input method.
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Tab') root.classList.add('keyboard-user');
  });
  document.addEventListener('pointerdown', () => root.classList.remove('keyboard-user'), { passive: true });
})();
