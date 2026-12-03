/* A plain link remains available when script or motion is disabled. */
(() => {
  if (!window.gsap || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  function proof() {
    const entry = document.body.dataset.screen === 'upload';
    const original = document.querySelector(entry ? '.example-original' : '#original, #proof-original img');
    const cutout = document.querySelector(entry ? '.example-cutout' : '#result, #proof-cutout img');
    if (!original?.complete || !original.naturalWidth) return null;
    const ready = cutout?.complete && !cutout.hidden && cutout.naturalWidth;
    const sourceFrame = entry ? document.querySelector('.example-proof') : document.querySelector('#image-frame') || original.parentElement;
    const rect = sourceFrame.getBoundingClientRect();
    const width = Math.min(rect.width, innerWidth - 32, 640);
    const height = width * original.naturalHeight / original.naturalWidth;
    const onScreen = rect.top >= 0 && rect.bottom <= innerHeight && rect.width <= innerWidth;
    const element = document.createElement('div');
    element.className = 'transition-proof';
    const split = Number(document.querySelector('#comparison')?.value || 50);
    element.style.setProperty('--proof-split',split+'%');
    Object.assign(element.style, {
      left:(onScreen ? rect.left : (innerWidth-width)/2)+'px',
      top:(onScreen ? rect.top : (innerHeight-height)/2)+'px',
      width:(onScreen ? rect.width : width)+'px',
      height:(onScreen ? rect.height : height)+'px',
    });
    const layers = ready ? [['cutout',cutout],['original',original],['matte',cutout]] : [['source',original]];
    for (const [name, source] of layers) {
      const layer = document.createElement('div');
      layer.className = 'transition-layer transition-'+name;
      const image = document.createElement('img');
      image.src = source.currentSrc || source.src;
      image.alt = '';
      layer.append(image);
      element.append(layer);
    }
    for (const text of ready ? ['Original','Matte','Cutout'] : []) {
      const label = document.createElement('span');
      label.className = 'transition-proof-label';
      label.textContent = text;
      if ((text === 'Original' && split < 23) || (text === 'Cutout' && split > 77) || (text === 'Matte' && (split < 23 || split > 77))) label.hidden = true;
      element.append(label);
    }
    return element;
  }
  function sheet() {
    const element = document.createElement('div');
    element.className = 'transition-sheet';
    element.setAttribute('aria-hidden', 'true');
    const refresh = () => {
      const alignedProof = proof();
      if (alignedProof) element.replaceChildren(alignedProof);
    };
    refresh();
    document.addEventListener('cutout:ready', refresh);
    const images = [...document.querySelectorAll('#original, #result, #proof-original img, #proof-cutout img, .example-original, .example-cutout')];
    images.forEach(image => image.addEventListener('load', refresh));
    element.cleanup = () => {
      document.removeEventListener('cutout:ready', refresh);
      images.forEach(image => image.removeEventListener('load', refresh));
    };
    document.body.append(element);
    return element;
  }
  try {
    if (sessionStorage.getItem('cutout-return') === '1') {
      sessionStorage.removeItem('cutout-return');
      const incoming = sheet();
      gsap.to(incoming, {clipPath:'inset(0 0 0 100%)',duration:0.24,ease:'power2.inOut',onComplete:() => {incoming.cleanup(); incoming.remove();}});
    }
  } catch {}
  let navigating = false;
  for (const link of document.querySelectorAll('a[href="/"], a[href="/guide.html"], a[href="/?inspect=rind"]')) {
    link.addEventListener('click', event => {
      if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      if (new URL(link.href).pathname === location.pathname) return;
      event.preventDefault();
      if (navigating) return;
      navigating = true;
      try { sessionStorage.setItem('cutout-return', '1'); } catch {}
      const outgoing = sheet();
      gsap.fromTo(outgoing, {clipPath:'inset(0 100% 0 0)'}, {clipPath:'inset(0 0% 0 0)',duration:0.2,ease:'power2.inOut',onComplete:() => {outgoing.cleanup(); location.assign(link.href);}});
    });
  }
  addEventListener('pageshow', event => {
    if (event.persisted) {
      navigating = false;
      for (const element of document.querySelectorAll('.transition-sheet')) {
        gsap.killTweensOf(element);
        element.cleanup?.();
        element.remove();
      }
    }
  });
})();
