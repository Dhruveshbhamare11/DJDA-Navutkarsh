import { useState } from "react";
import { AnimatePresence, motion, useMotionTemplate, useMotionValue, useSpring } from "framer-motion";
import { SAMPLE_MODEL_REPORT } from "../data/sampleData.js";
import { AnimatedNumber } from "./AnimatedNumber.jsx";
import { PulseDot } from "./PulseDot.jsx";

const TEXT_REVEAL_CONTAINER = {
  hidden: {},
  visible: { transition: { staggerChildren: 0.06, delayChildren: 0.02 } }
};

const LINE_REVEAL_ITEM = {
  hidden: { opacity: 0, y: 22 },
  visible: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.42, ease: [0.22, 1, 0.36, 1] }
  }
};

const HERO_SCENARIOS = [
  {
    id: "arjun",
    label: "Arjun · Theft",
    msg: "My phone was stolen on the train and someone used my card **** with OTP ****.",
    alertTitle: "Harm Risk Detected",
    alertSub: "Possible fraud + high urgency",
    laneText: "Lane: Red Alert",
    badgeText: "Priority: High",
    actionTitle: "Route to Fraud & Security",
    actionSub: "Human specialist first · Secrets masked"
  },
  {
    id: "ramesh",
    label: "Ramesh · Unsure",
    msg: "Card not working at shop please check pin ****.",
    alertTitle: "Ambiguous Request",
    alertSub: "Shortlist of 2 intents — ask before guessing",
    laneText: "Lane: One Question",
    badgeText: "Clarify First",
    actionTitle: "Ask Two Simple Buttons",
    actionSub: "Declined payment vs. Blocked PIN"
  },
  {
    id: "priya",
    label: "Priya · Transfer",
    msg: "I sent Rs 12000 to my sister two hours ago and it still has not arrived.",
    alertTitle: "High Confidence Route",
    alertSub: "Desk confidence 92% · Shortlist 1",
    laneText: "Lane: Auto Routed",
    badgeText: "Calm Reply",
    actionTitle: "Route to Transfers Desk",
    actionSub: "Instant calm update · Zero promises"
  }
];

/**
 * Hero landing view with staggered editorial text reveal, live-morphing
 * 3D-tilt IntentFit preview card, and 3D scroll-unfolding feature strip.
 */
export function HeroOverview({ backendStatus, onOpenCustomer, onOpenControl }) {
  const [scenarioIdx, setScenarioIdx] = useState(0);
  const activeScenario = HERO_SCENARIOS[scenarioIdx] || HERO_SCENARIOS[0];

  const rawRotateX = useMotionValue(0);
  const rawRotateY = useMotionValue(0);
  const glareX = useMotionValue(50);
  const glareY = useMotionValue(30);

  const rotateX = useSpring(rawRotateX, { stiffness: 180, damping: 20 });
  const rotateY = useSpring(rawRotateY, { stiffness: 180, damping: 20 });
  const glareBg = useMotionTemplate`radial-gradient(circle at ${glareX}% ${glareY}%, rgba(255,255,255,0.14), transparent 55%)`;

  function handlePointerMove(event) {
    const rect = event.currentTarget.getBoundingClientRect();
    const px = (event.clientX - rect.left) / rect.width;
    const py = (event.clientY - rect.top) / rect.height;
    rawRotateY.set((px - 0.5) * 11);
    rawRotateX.set((0.5 - py) * 11);
    glareX.set(Math.round(px * 100));
    glareY.set(Math.round(py * 100));
  }

  function handlePointerLeave() {
    rawRotateX.set(0);
    rawRotateY.set(0);
    glareX.set(50);
    glareY.set(30);
  }

  return (
    <motion.section
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0, y: -10 }}
      transition={{ duration: 0.35 }}
    >
      <div className="hero-grid">
        {/* Left Editorial Column */}
        <motion.div
          style={{ display: "grid", gap: "22px" }}
          variants={TEXT_REVEAL_CONTAINER}
          initial="hidden"
          animate="visible"
        >
          <motion.span className="eyebrow-coral" variants={LINE_REVEAL_ITEM}>
            Harm-Aware Customer Support Triage
          </motion.span>

          <h1 className="hero-headline" style={{ fontSize: "clamp(2.2rem, 4.8vw, 4.1rem)" }}>
            <span style={{ display: "block", overflow: "hidden" }}>
              <motion.span style={{ display: "block" }} variants={LINE_REVEAL_ITEM}>
                Understand intent.
              </motion.span>
            </span>
            <span style={{ display: "block", overflow: "hidden" }}>
              <motion.span style={{ display: "block" }} variants={LINE_REVEAL_ITEM}>
                Prevent harm.
              </motion.span>
            </span>
            <span style={{ display: "block", overflow: "hidden" }}>
              <motion.span style={{ display: "block" }} variants={LINE_REVEAL_ITEM}>
                Route with <span className="script-coral">confidence.</span>
              </motion.span>
            </span>
          </h1>

          <motion.p
            variants={LINE_REVEAL_ITEM}
            style={{ color: "var(--text-mid)", fontSize: "1.05rem", lineHeight: 1.62, maxWidth: "520px", margin: 0 }}
          >
            IntentFit goes beyond keywords — using fine-tuned DistilBERT and 4-lane harm routing to catch theft, ask
            one clear question when unsure, and protect every customer.
          </motion.p>

          <motion.div
            variants={LINE_REVEAL_ITEM}
            style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: "22px", marginTop: "6px" }}
          >
            <motion.button
              type="button"
              className="coral-pill-cta"
              whileHover={{ scale: 1.03 }}
              whileTap={{ scale: 0.97 }}
              onClick={onOpenCustomer}
            >
              <span>See IntentFit in Action</span>
              <span aria-hidden="true">→</span>
            </motion.button>
            <button type="button" className="text-underline-btn" onClick={onOpenControl}>
              View Rush Hour Proof
            </button>
          </motion.div>
        </motion.div>

        {/* Right Frosted Glass 3D Card */}
        <div style={{ perspective: "1100px" }}>
          <motion.div
            initial={{ opacity: 0, scale: 0.84, rotate: -7, x: 24, y: 30 }}
            animate={{ opacity: 1, scale: 1, rotate: 0, x: 0, y: 0 }}
            transition={{ type: "spring", stiffness: 190, damping: 16, mass: 0.8, delay: 0.05 }}
            style={{ rotateX, rotateY, transformStyle: "preserve-3d" }}
            onPointerMove={handlePointerMove}
            onPointerLeave={handlePointerLeave}
          >
            <motion.div
              layout
              className="glass-card panel-pad"
              style={{ transformStyle: "preserve-3d" }}
              animate={{
                x: [0, 4, 0, -4, 0],
                y: [0, -6, 0, 5, 0],
                rotate: [0, 0.85, 0, -0.85, 0]
              }}
              transition={{ duration: 4.5, repeat: Infinity, ease: "easeInOut", delay: 0.5 }}
            >
              <motion.div
                aria-hidden="true"
                style={{
                  position: "absolute",
                  inset: 0,
                  borderRadius: "22px",
                  pointerEvents: "none",
                  background: glareBg
                }}
              />

              {/* Card Header + Live Scenario Switcher */}
              <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: "8px", paddingBottom: "14px", borderBottom: "1px solid var(--hairline-soft)" }}>
                <div style={{ display: "inline-flex", alignItems: "center", gap: "9px", fontWeight: 700, fontSize: "1.05rem" }}>
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="#ea7352" aria-hidden="true">
                    <path d="M12 2L14.6 9.4L22 12L14.6 14.6L12 22L9.4 14.6L2 12L9.4 9.4L12 2Z" />
                  </svg>
                  <span>IntentFit</span>
                </div>

                <div style={{ display: "inline-flex", gap: "4px", flexWrap: "wrap" }}>
                  {HERO_SCENARIOS.map((sc, idx) => (
                    <button
                      key={sc.id}
                      type="button"
                      onClick={() => setScenarioIdx(idx)}
                      style={{
                        position: "relative",
                        border: "1px solid var(--hairline-soft)",
                        background: idx === scenarioIdx ? "rgba(234,115,82,0.2)" : "transparent",
                        color: idx === scenarioIdx ? "var(--text-high)" : "var(--text-low)",
                        borderRadius: "999px",
                        padding: "3px 9px",
                        fontSize: "0.7rem",
                        fontWeight: 700,
                        cursor: "pointer"
                      }}
                    >
                      {sc.label}
                    </button>
                  ))}
                </div>

                <span style={{ display: "inline-flex", alignItems: "center", gap: "8px", fontSize: "0.82rem", color: "var(--text-mid)", fontWeight: 600 }}>
                  <PulseDot color={backendStatus.online ? "#34d399" : "#ea7352"} />
                  {backendStatus.online ? "Live" : "Sample"}
                </span>
              </div>

              {/* Card Split Body */}
              <div className="preview-split" style={{ transformStyle: "preserve-3d" }}>
                <AnimatePresence mode="wait">
                  <motion.div
                    key={activeScenario.id}
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -6 }}
                    transition={{ duration: 0.22 }}
                    style={{ display: "grid", gap: "12px", transformStyle: "preserve-3d" }}
                  >
                    <div className="chat-bubble-dark">
                      <div style={{ display: "flex", gap: "10px", alignItems: "flex-start" }}>
                        <span style={{ width: "26px", height: "26px", borderRadius: "999px", background: "var(--surface-bubble)", display: "grid", placeItems: "center", flexShrink: 0, fontSize: "0.78rem" }}>
                          👤
                        </span>
                        <div>
                          <div>{activeScenario.msg}</div>
                          <div className="tabular-mono" style={{ fontSize: "0.72rem", color: "var(--text-low)", textAlign: "right", marginTop: "4px" }}>
                            Just now
                          </div>
                        </div>
                      </div>
                    </div>

                    <div className="harm-alert-box" style={{ transform: "translateZ(22px)" }}>
                      <div style={{ display: "flex", gap: "10px", alignItems: "flex-start" }}>
                        <span style={{ color: "#ea7352", fontWeight: 800, fontSize: "1.1rem" }} aria-hidden="true">⚠</span>
                        <div style={{ flex: 1 }}>
                          <div style={{ fontWeight: 700, fontSize: "0.94rem" }}>{activeScenario.alertTitle}</div>
                          <div style={{ fontSize: "0.82rem", color: "var(--text-mid)", marginTop: "2px" }}>
                            {activeScenario.alertSub}
                          </div>
                          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", marginTop: "10px", flexWrap: "wrap" }}>
                            <span className="tabular-mono" style={{ fontSize: "0.78rem", color: "var(--text-high)" }}>
                              {activeScenario.laneText}
                            </span>
                            <span style={{ padding: "3px 10px", borderRadius: "999px", background: "rgba(234,115,82,0.28)", border: "1px solid rgba(234,115,82,0.5)", fontSize: "0.74rem", fontWeight: 700 }}>
                              {activeScenario.badgeText}
                            </span>
                          </div>
                        </div>
                      </div>
                    </div>

                    <div style={{ fontSize: "0.78rem", color: "var(--text-mid)", fontWeight: 600 }}>→ Next Best Action</div>

                    <div className="next-action-card" style={{ transform: "translateZ(14px)" }}>
                      <span style={{ fontSize: "1.1rem" }} aria-hidden="true">🎧</span>
                      <div>
                        <div style={{ fontWeight: 700, fontSize: "0.88rem" }}>{activeScenario.actionTitle}</div>
                        <div style={{ fontSize: "0.76rem", color: "var(--text-low)" }}>{activeScenario.actionSub}</div>
                      </div>
                    </div>
                  </motion.div>
                </AnimatePresence>

                {/* Right Metrics Column */}
                <div className="glance-column">
                  <div style={{ fontSize: "0.7rem", fontWeight: 700, letterSpacing: "0.1em", color: "var(--text-low)", textTransform: "uppercase" }}>
                    IntentFit
                    <br />
                    At a Glance
                  </div>

                  <div>
                    <div className="tabular-mono" style={{ fontSize: "1.65rem", fontWeight: 700 }}>
                      <AnimatedNumber value={SAMPLE_MODEL_REPORT.fineTunedMacroF1Pct} decimals={1} suffix="%" />
                    </div>
                    <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.74rem", color: "var(--text-low)", marginTop: "2px" }}>
                      <span>Macro-F1</span>
                      <span style={{ color: "#10b981" }}>{backendStatus.online ? "MEASURED" : "SAMPLE"}</span>
                    </div>
                  </div>

                  <div>
                    <div className="tabular-mono" style={{ fontSize: "1.65rem", fontWeight: 700 }}>
                      <AnimatedNumber value={SAMPLE_MODEL_REPORT.oursHarmTotal} decimals={1} />
                    </div>
                    <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.74rem", color: "var(--text-low)", marginTop: "2px" }}>
                      <span>Harm Score</span>
                      <span style={{ color: "#10b981" }}>vs {SAMPLE_MODEL_REPORT.baselineHarmTotal}</span>
                    </div>
                  </div>

                  <div>
                    <div className="tabular-mono" style={{ fontSize: "1.65rem", fontWeight: 700 }}>
                      <AnimatedNumber value={SAMPLE_MODEL_REPORT.cpuSingleLatencyMs} suffix="ms" />
                    </div>
                    <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.74rem", color: "var(--text-low)", marginTop: "2px" }}>
                      <span>CPU Speed</span>
                      <span style={{ color: "#10b981" }}>1 msg</span>
                    </div>
                  </div>

                  <svg viewBox="0 0 120 34" width="100%" height="34" aria-hidden="true">
                    <motion.path
                      d="M2 28 C 28 28, 42 26, 62 18 C 82 10, 96 14, 114 10"
                      fill="none"
                      stroke="#ea7352"
                      strokeWidth="2.4"
                      strokeLinecap="round"
                      initial={{ pathLength: 0 }}
                      animate={{ pathLength: 1 }}
                      transition={{ duration: 1.1, delay: 0.3, ease: "easeOut" }}
                    />
                    <motion.circle
                      cx="114"
                      cy="10"
                      r="3.5"
                      fill="#ea7352"
                      initial={{ scale: 0 }}
                      animate={{ scale: 1 }}
                      transition={{ delay: 1.35 }}
                    />
                  </svg>
                </div>
              </div>
            </motion.div>
          </motion.div>
        </div>
      </div>

      {/* Bottom 3-Column Feature Strip with 3D Scroll Unfold */}
      <div style={{ perspective: "1000px" }}>
        <motion.div
          className="feature-strip"
          initial={{ opacity: 0, y: 20, rotateX: 12 }}
          whileInView={{ opacity: 1, y: 0, rotateX: 0 }}
          viewport={{ once: true, amount: 0.2 }}
          transition={{ duration: 0.55, ease: [0.22, 1, 0.36, 1] }}
        >
          <div className="feature-cell">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#ea7352" strokeWidth="2" style={{ flexShrink: 0, marginTop: "2px" }} aria-hidden="true">
              <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
              <path d="m9 12 2 2 4-4" />
            </svg>
            <div>
              <div style={{ fontWeight: 700, fontSize: "1.02rem", marginBottom: "4px" }}>Detect Harm Early</div>
              <div style={{ color: "var(--text-mid)", fontSize: "0.88rem", lineHeight: 1.5 }}>
                Catch theft, fraud, and distress in the Red Alert lane before auto-routing.
              </div>
            </div>
          </div>

          <div className="feature-cell">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#ea7352" strokeWidth="2" style={{ flexShrink: 0, marginTop: "2px" }} aria-hidden="true">
              <circle cx="12" cy="12" r="9" />
              <circle cx="12" cy="12" r="4" />
              <path d="M12 2v3M12 19v3M2 12h3M19 12h3" />
            </svg>
            <div>
              <div style={{ fontWeight: 700, fontSize: "1.02rem", marginBottom: "4px" }}>Understand True Intent</div>
              <div style={{ color: "var(--text-mid)", fontSize: "0.88rem", lineHeight: 1.5 }}>
                Fine-tuned DistilBERT across 77 BANKING77 intents with conformal shortlists.
              </div>
            </div>
          </div>

          <div className="feature-cell">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#ea7352" strokeWidth="2" style={{ flexShrink: 0, marginTop: "2px" }} aria-hidden="true">
              <path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z" />
            </svg>
            <div>
              <div style={{ fontWeight: 700, fontSize: "1.02rem", marginBottom: "4px" }}>Route Smarter</div>
              <div style={{ color: "var(--text-mid)", fontSize: "0.88rem", lineHeight: 1.5 }}>
                Ask one clear question when unsure, or escalate calmly to a specialist.
              </div>
            </div>
          </div>
        </motion.div>
      </div>
    </motion.section>
  );
}
