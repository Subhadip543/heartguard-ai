import { gsap } from "gsap";
import { isMotionReduced } from "./ripple";

/**
 * Shared GSAP animation helpers with automatic reduced-motion guards,
 * `clearProps: "transform"` safety for stacking contexts, and unmount cleanup.
 */
export function animateStaggeredEntrance(scopeEl, selector, options = {}) {
  if (!scopeEl || isMotionReduced()) return () => {};

  const {
    y = 14,
    duration = 0.36,
    stagger = 0.045,
    delay = 0,
    ease = "power2.out",
  } = options;

  const ctx = gsap.context(() => {
    const targets = scopeEl.querySelectorAll(selector);
    if (!targets.length) return;
    gsap.fromTo(
      targets,
      { opacity: 0, y },
      {
        opacity: 1,
        y: 0,
        duration,
        stagger,
        delay,
        ease,
        clearProps: "transform,opacity",
      }
    );
  }, scopeEl);

  return () => ctx.revert();
}

export function animateHeroExperience(heroEl) {
  if (!heroEl || isMotionReduced()) return () => {};

  const ctx = gsap.context(() => {
    const tl = gsap.timeline({ defaults: { ease: "power3.out" } });
    const heading = heroEl.querySelector(".hero-content h1");
    const desc = heroEl.querySelector(".hero-content > p");
    const actions = heroEl.querySelector(".hero-buttons");
    const visual = heroEl.querySelector(".hero-image");
    const heartImg = heroEl.querySelector(".hero-image img");

    if (heading) {
      tl.fromTo(heading, { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: 0.42, clearProps: "transform" });
    }
    if (desc) {
      tl.fromTo(desc, { opacity: 0, y: 10 }, { opacity: 1, y: 0, duration: 0.34, clearProps: "transform" }, "-=0.22");
    }
    if (actions) {
      tl.fromTo(actions, { opacity: 0, y: 10 }, { opacity: 1, y: 0, duration: 0.34, clearProps: "transform" }, "-=0.2");
    }
    if (visual) {
      tl.fromTo(visual, { opacity: 0, scale: 0.96 }, { opacity: 1, scale: 1, duration: 0.44, clearProps: "transform" }, "-=0.28");
    }
    if (heartImg) {
      gsap.to(heartImg, {
        y: -7,
        duration: 3.1,
        yoyo: true,
        repeat: -1,
        ease: "sine.inOut",
      });
    }
  }, heroEl);

  return () => ctx.revert();
}

export function animateRegionFeedback(el) {
  if (!el || isMotionReduced()) return;
  gsap.fromTo(
    el,
    { opacity: 0.65, y: 6 },
    { opacity: 1, y: 0, duration: 0.28, ease: "power2.out", clearProps: "transform" }
  );
}
