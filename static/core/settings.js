(() => {
  'use strict';
  const root = document.querySelector('[data-settings]');
  if (!root) return;
  const links = Array.from(root.querySelectorAll('[data-settings-tab]'));
  const panels = Array.from(root.querySelectorAll('[data-settings-panel]'));
  function select() {
    const section = location.hash.slice(1);
    const current = links.some(link => link.dataset.settingsTab === section) ? section : 'account';
    links.forEach(link => {
      if (link.dataset.settingsTab === current) link.setAttribute('aria-current', 'page');
      else link.removeAttribute('aria-current');
    });
    panels.forEach(panel => { panel.hidden = panel.dataset.settingsPanel !== current; });
  }
  links.forEach(link => link.addEventListener('click', event => {
    event.preventDefault();
    history.pushState(null, '', link.getAttribute('href'));
    select();
    if (root.getBoundingClientRect().top < 0) root.scrollIntoView({block:'start'});
  }));
  window.addEventListener('popstate', select);
  window.addEventListener('hashchange', select);
  select();
})();
