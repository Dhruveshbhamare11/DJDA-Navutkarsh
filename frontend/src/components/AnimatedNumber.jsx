import { useEffect, useState } from "react";
import { animate } from "framer-motion";

/**
 * Smoothly animates a numeric value from its previous value to the target.
 */
export function AnimatedNumber({ value, decimals = 0, suffix = "", duration = 0.9 }) {
  const [display, setDisplay] = useState(0);

  useEffect(() => {
    const target = Number(value) || 0;
    const controls = animate(display, target, {
      duration,
      ease: [0.22, 1, 0.36, 1],
      onUpdate: (latest) => setDisplay(latest)
    });
    return () => controls.stop();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value, duration]);

  return (
    <>
      {display.toFixed(decimals)}
      {suffix}
    </>
  );
}
