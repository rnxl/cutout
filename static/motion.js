/* The workspace is readable before scripts load. Motion only confirms changes. */
(() => {
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  let scroll = null;
  let tick = null;

  function stop() {
    if (tick && window.gsap) window.gsap.ticker.remove(tick);
    tick = null;
    scroll?.destroy();
    scroll = null;
  }

  function start() {
    stop();
    if (reduced.matches || !window.gsap || !window.Lenis || !window.ScrollTrigger) return;
    gsap.registerPlugin(ScrollTrigger);
    scroll = new Lenis({autoRaf:false, smoothWheel:true, syncTouch:false, lerp:0.13});
    scroll.on('scroll', ScrollTrigger.update);
    tick = time => scroll?.raf(time * 1000);
    gsap.ticker.add(tick);
    document.fonts?.ready.then(() => { if (scroll) ScrollTrigger.refresh(); });
  }

  window.CutoutMotion = {
    resultReady() {
      if (!reduced.matches && window.gsap) {
        gsap.fromTo('#result', {opacity:0.8}, {opacity:1, duration:0.2, ease:'power2.out', overwrite:true});
      }
    },
  };
  reduced.addEventListener('change', start);
  addEventListener('pagehide', stop);
  addEventListener('pageshow', event => { if (event.persisted) start(); });
  start();
})();
