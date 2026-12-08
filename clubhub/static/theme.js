// Run before the stylesheet so a saved theme is applied before first paint.
(() => {
  const key = 'clubhub-theme';
  const system = window.matchMedia('(prefers-color-scheme: dark)');
  const normalize = (value) => ['light', 'dark', 'system'].includes(value) ? value : 'system';
  const storedPreference = () => {
    try { return normalize(window.localStorage.getItem(key)); }
    catch { return 'system'; }
  };
  let preference = storedPreference();

  const apply = () => {
    const root = document.documentElement;
    root.classList.add('theme-changing');
    root.dataset.theme = preference === 'system' ? (system.matches ? 'dark' : 'light') : preference;
    // Theme changes should snap rather than animate every surface at once.
    void root.offsetHeight;
    window.requestAnimationFrame(() => root.classList.remove('theme-changing'));
    window.dispatchEvent(new Event('clubhub:themechange'));
  };

  window.ClubHubTheme = {
    getPreference: () => preference,
    setPreference: (value) => {
      preference = normalize(value);
      try { window.localStorage.setItem(key, preference); }
      catch { /* Theme changes still work when browser storage is blocked. */ }
      apply();
    },
  };
  system.addEventListener('change', () => { if (preference === 'system') apply(); });
  window.addEventListener('storage', (event) => {
    if (event.key === key || event.key === null) {
      preference = normalize(event.newValue);
      apply();
    }
  });
  window.addEventListener('pageshow', () => {
    // Re-read stored choices when returning to a page in the browser cache.
    try { preference = normalize(window.localStorage.getItem(key)); }
    catch { /* Keep the current in-memory choice. */ }
    apply();
  });
  apply();
})();
