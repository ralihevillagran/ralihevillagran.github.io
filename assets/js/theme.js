/* Dark mode switch. The initial theme is set in _includes/head.html. */
(function () {
  var root = document.documentElement;
  var button = document.querySelector('.theme-toggle');
  if (!button) { return; }

  function saved() {
    try { return localStorage.getItem('theme'); } catch (e) { return null; }
  }

  function show(dark) {
    root.classList.toggle('dark', dark);
    button.setAttribute('aria-pressed', String(dark));
    button.title = dark ? 'Switch to light mode' : 'Switch to dark mode';
  }

  show(root.classList.contains('dark'));

  button.addEventListener('click', function () {
    var dark = !root.classList.contains('dark');
    show(dark);
    try { localStorage.setItem('theme', dark ? 'dark' : 'light'); } catch (e) {}
  });

  // Follow the device's setting until the visitor chooses a theme
  var system = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)');
  if (system && system.addEventListener) {
    system.addEventListener('change', function (event) {
      if (!saved()) { show(event.matches); }
    });
  }
})();
