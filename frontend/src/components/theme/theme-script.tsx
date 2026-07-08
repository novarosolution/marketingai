/** Inline script — runs before paint to avoid theme flash. */
export function ThemeScript() {
  const script = `
(function() {
  try {
    var mode = localStorage.getItem('novaro_theme') || 'system';
    var dark = mode === 'dark' || (mode === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches);
    document.documentElement.dataset.theme = dark ? 'dark' : 'light';
  } catch (e) {
    document.documentElement.dataset.theme = 'dark';
  }
})();
`;
  return <script dangerouslySetInnerHTML={{ __html: script }} />;
}
