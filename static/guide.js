/* One full-size proof on phones; all three remain visible without JavaScript. */
(() => {
  const media = matchMedia('(max-width: 520px)');
  for (const tabs of document.querySelectorAll('.proof-tabs')) {
  const buttons = [...tabs.querySelectorAll('[role="tab"]')];
  const panels = buttons.map(button => document.getElementById(button.getAttribute('aria-controls')));
  let selected = 0;
  function show(index, focus = false) {
    selected = index;
    buttons.forEach((button, i) => {
      button.setAttribute('aria-selected', String(i === index));
      button.tabIndex = i === index ? 0 : -1;
      panels[i].hidden = media.matches && i !== index;
    });
    if (focus) buttons[index].focus();
  }
  function layout() {
    tabs.hidden = !media.matches;
    document.body.classList.toggle('mobile-proof', media.matches);
    panels.forEach((panel, index) => {
      if (media.matches) {
        panel.setAttribute('role', 'tabpanel');
        panel.setAttribute('aria-labelledby', buttons[index].id);
      } else {
        panel.removeAttribute('role');
        panel.removeAttribute('aria-labelledby');
      }
    });
    show(selected);
  }
  buttons.forEach((button, index) => {
    button.addEventListener('click', () => show(index));
    button.addEventListener('keydown', event => {
      let next;
      if (event.key === 'ArrowRight') next = (selected + 1) % buttons.length;
      if (event.key === 'ArrowLeft') next = (selected + buttons.length - 1) % buttons.length;
      if (event.key === 'Home') next = 0;
      if (event.key === 'End') next = buttons.length - 1;
      if (next !== undefined) { event.preventDefault(); show(next, true); }
    });
  });
  media.addEventListener('change', layout);
  layout();
  }
  document.documentElement.classList.remove('proof-boot');
})();
