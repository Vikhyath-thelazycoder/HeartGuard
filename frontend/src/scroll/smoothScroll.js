/** Lenis smooth scrolling wired to GSAP ScrollTrigger; disabled for reduced motion. */
import Lenis from 'lenis';
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';

gsap.registerPlugin(ScrollTrigger);

export function setupSmoothScroll({ reducedMotion }) {
  if (reducedMotion) return { lenis: null, destroy() {} };
  const lenis = new Lenis({ duration: 1.15, smoothWheel: true });
  lenis.on('scroll', ScrollTrigger.update);
  const tick = (time) => lenis.raf(time * 1000);
  gsap.ticker.add(tick);
  gsap.ticker.lagSmoothing(0);
  return {
    lenis,
    destroy() {
      gsap.ticker.remove(tick);
      lenis.destroy();
    },
  };
}

/** Smoothed (scrubbed) progress of the hero/anatomy journey, reported to onProgress(0..1). */
export function trackJourney(element, onProgress) {
  const proxy = { p: 0 };
  const tween = gsap.to(proxy, {
    p: 1,
    ease: 'none',
    onUpdate: () => onProgress(proxy.p),
    scrollTrigger: { trigger: element, start: 'top top', end: 'bottom bottom', scrub: 0.8 },
  });
  return () => {
    tween.scrollTrigger?.kill();
    tween.kill();
  };
}

export { ScrollTrigger };
