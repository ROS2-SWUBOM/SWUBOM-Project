import { useEffect, useState } from "react";

const reduced = () =>
  typeof matchMedia !== "undefined" && matchMedia("(prefers-reduced-motion: reduce)").matches;

/* Animates a number from 0 (or previous value) to `target` with an ease-out curve.
   Returns the current animated value. Respects prefers-reduced-motion. */
export function useCountUp(target: number, duration = 900, decimals = 0): number {
  const [val, setVal] = useState(reduced() ? target : 0);

  useEffect(() => {
    if (reduced()) { setVal(target); return; }
    let raf = 0;
    const from = 0;
    const t0 = performance.now();
    const tick = (now: number) => {
      const p = Math.min(1, (now - t0) / duration);
      const e = 1 - Math.pow(1 - p, 3);
      const v = from + (target - from) * e;
      setVal(Number(v.toFixed(decimals)));
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target, duration, decimals]);

  return val;
}
