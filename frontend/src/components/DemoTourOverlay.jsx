import { useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";

/**
 * Floating iOS-glass Guided Demo controller bar.
 * Lets judges and first-time users step through or auto-play all 5 IntentFit stages.
 */
export function DemoTourOverlay({
  isOpen,
  steps,
  currentStep,
  isAutoPlaying,
  onPrev,
  onNext,
  onToggleAuto,
  onClose
}) {
  useEffect(() => {
    if (!isOpen || !isAutoPlaying) return;
    const timer = setInterval(() => {
      onNext();
    }, 3200);
    return () => clearInterval(timer);
  }, [isOpen, isAutoPlaying, onNext]);

  const active = steps[currentStep] || steps[0];

  return (
    <AnimatePresence>
      {isOpen && active && (
        <div
          style={{
            position: "fixed",
            bottom: "20px",
            left: 0,
            right: 0,
            display: "flex",
            justifyContent: "center",
            padding: "0 14px",
            pointerEvents: "none",
            zIndex: 50
          }}
        >
          <motion.aside
            aria-label="Guided Interactive Demo"
            initial={{ opacity: 0, y: 28, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 28, scale: 0.96 }}
            transition={{ type: "spring", stiffness: 320, damping: 24 }}
            className="glass-card"
            style={{
              pointerEvents: "auto",
              width: "min(740px, 100%)",
              padding: "16px 20px",
              display: "grid",
              gap: "12px"
            }}
          >
          <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: "10px" }}>
            <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
              <span className="status-chip is-sample">
                DEMO {currentStep + 1}/{steps.length}
              </span>
              <strong style={{ fontSize: "0.96rem" }}>{active.title}</strong>
            </div>

            <div style={{ display: "flex", gap: "6px" }}>
              {steps.map((step, idx) => (
                <span
                  key={step.id}
                  style={{
                    width: idx === currentStep ? "20px" : "7px",
                    height: "7px",
                    borderRadius: "999px",
                    background: idx === currentStep ? "#ea7352" : "var(--hairline)",
                    transition: "all 0.25s ease"
                  }}
                />
              ))}
            </div>
          </div>

          <p style={{ margin: 0, fontSize: "0.9rem", color: "var(--text-mid)", lineHeight: 1.5 }}>
            {active.caption}
          </p>

          <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: "10px" }}>
            <div style={{ display: "flex", gap: "8px" }}>
              <button type="button" className="ghost-btn" onClick={onPrev} disabled={currentStep === 0}>
                ← Prev
              </button>
              <button type="button" className="ghost-btn" onClick={onToggleAuto}>
                {isAutoPlaying ? "Pause" : "Auto-Play"}
              </button>
              <button type="button" className="coral-pill-cta" style={{ padding: "8px 16px", fontSize: "0.84rem" }} onClick={onNext}>
                {currentStep === steps.length - 1 ? "Finish Tour" : "Next →"}
              </button>
            </div>
            <button type="button" className="ghost-btn" onClick={onClose}>
              Exit Demo
            </button>
          </div>
          </motion.aside>
        </div>
      )}
    </AnimatePresence>
  );
}
