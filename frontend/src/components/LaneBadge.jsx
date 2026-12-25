import { motion } from "framer-motion";

const LANE_COPY = {
  red: { label: "Red Alert · Human First", dot: "●" },
  question: { label: "One Question", dot: "?" },
  auto: { label: "Auto Routed", dot: "✓" },
  human: { label: "Human Review", dot: "↗" }
};

/**
 * Semantic routing badge combining colour tint and explicit label text.
 */
export function LaneBadge({ lane }) {
  const key = LANE_COPY[lane] ? lane : "human";
  const info = LANE_COPY[key];

  return (
    <motion.span
      className={`lane-pill lane-${key}`}
      initial={{ opacity: 0, scale: 0.94 }}
      animate={{ opacity: 1, scale: 1 }}
      transition={{ type: "spring", stiffness: 360, damping: 28 }}
    >
      <span aria-hidden="true">{info.dot}</span>
      <span>{info.label}</span>
    </motion.span>
  );
}
