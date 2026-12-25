import { motion, useScroll, useTransform } from "framer-motion";

/**
 * Fluted architectural glass backdrop with drifting ambient light orbs
 * behind frosted iOS glass cards and pill toggles.
 */
export function AmbientBackdrop() {
  const { scrollYProgress } = useScroll();
  const subtleShift = useTransform(scrollYProgress, [0, 1], [0, -60]);

  return (
    <>
      <div
        aria-hidden="true"
        style={{ position: "fixed", inset: 0, pointerEvents: "none", zIndex: 0, overflow: "hidden" }}
      >
        <motion.div
          animate={{ x: [0, 28, -16, 0], y: [0, -24, 18, 0], scale: [1, 1.08, 0.96, 1] }}
          transition={{ duration: 16, repeat: Infinity, ease: "easeInOut" }}
          style={{
            position: "absolute",
            top: "12%",
            right: "10%",
            width: "420px",
            height: "420px",
            borderRadius: "999px",
            background: "radial-gradient(circle, rgba(234, 115, 82, 0.16) 0%, transparent 70%)",
            filter: "blur(64px)"
          }}
        />
        <motion.div
          animate={{ x: [0, -24, 20, 0], y: [0, 22, -16, 0], scale: [1, 0.94, 1.06, 1] }}
          transition={{ duration: 19, repeat: Infinity, ease: "easeInOut" }}
          style={{
            position: "absolute",
            bottom: "8%",
            left: "8%",
            width: "460px",
            height: "460px",
            borderRadius: "999px",
            background: "radial-gradient(circle, rgba(114, 142, 196, 0.18) 0%, transparent 70%)",
            filter: "blur(72px)"
          }}
        />
      </div>

      <motion.div
        className="fluted-backdrop"
        style={{ y: subtleShift }}
        aria-hidden="true"
      />
    </>
  );
}
