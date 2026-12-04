export function initThemeSwitch() {
  let dark = document.documentElement.classList.contains('dark');

  const render = () => {
    document.documentElement.classList.toggle('dark', dark);
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', dark ? '#09090b' : '#fafafa');
    document.querySelectorAll('[data-theme-switch]').forEach(button => {
      button.setAttribute('aria-checked', String(dark));
    });
  };

  render();
  document.addEventListener('astro:after-swap', render);
  document.addEventListener('click', event => {
    if (!(event.target instanceof Element) || !event.target.closest('[data-theme-switch]')) return;
    dark = !dark;
    render();
    try {
      localStorage.setItem('theme', dark ? 'dark' : 'light');
    } catch {
      // The selection remains active during in-app navigation.
    }
  });
  window.addEventListener('storage', event => {
    if (event.key !== 'theme') return;
    dark = event.newValue !== 'light';
    render();
  });
}
