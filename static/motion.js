/* The workspace is readable before scripts load. Motion only confirms changes. */
(() => {
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  let scroll = null;
  let tick = null;
  let resultTween = null;

  function finishResult() {
    const previous = resultTween;
    resultTween = null;
    previous?.kill();
    document.getElementById('stage')?.removeAttribute('data-revealing');
    document.getElementById('image-frame')?.style.removeProperty('--reveal');
  }

  function stop() {
    finishResult();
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
    cancelResult: finishResult,
    resultReady() {
      finishResult();
      if (!reduced.matches && window.gsap) {
        const stage = document.getElementById('stage');
        const frame = document.getElementById('image-frame');
        stage.setAttribute('data-revealing','true');
        resultTween = gsap.fromTo(frame, {'--reveal':'104%'}, {'--reveal':'-4%',duration:0.4,ease:'power2.inOut',overwrite:true,onComplete:finishResult});
      }
    },
  };
  reduced.addEventListener('change', start);
  addEventListener('pagehide', stop);
  addEventListener('pageshow', event => { if (event.persisted) start(); });
  start();
})();
