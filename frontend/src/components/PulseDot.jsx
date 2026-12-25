import { motion } from "framer-motion";

/**
 * Status dot with a subtle expanding sonar pulse ring.
 */
export function PulseDot({ color = "#ea7352", size = 8 }) {
  return (
    <span style={{ position: "relative", display: "inline-grid", placeItems: "center", width: size, height: size }}>
      <motion.span
        aria-hidden="true"
        style={{
          position: "absolute",
          inset: 0,
          borderRadius: "999px",
          background: color
        }}
        animate={{ scale: [1, 2.3], opacity: [0.65, 0] }}
        transition={{ duration: 1.8, repeat: Infinity, ease: "easeOut" }}
      />
      <span
        style={{
          width: size,
          height: size,
          borderRadius: "999px",
          background: color,
          position: "relative"
        }}
      />
    </span>
  );
}
