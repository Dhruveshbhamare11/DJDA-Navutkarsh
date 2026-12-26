import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { SAMPLE_PERSONA_PROMPTS } from "../data/sampleData.js";
import { maskSensitiveTokens } from "../utils/maskSecrets.js";
import { routeCustomerMessage, submitClarifyingAnswer } from "../services/triageApi.js";
import { LaneBadge } from "./LaneBadge.jsx";
import { ProtectionClockCard } from "./ProtectionClockCard.jsx";
import { VoiceMicControl } from "./VoiceMicControl.jsx";

/**
 * Customer-facing support chat screen.
 * Includes calm composer, secret masking, one-question option buttons,
 * 3D coin-flip confirmation ring, path-drawn arcs, and Agent Console jump.
 */
export function CustomerChatView({
  autoThreshold,
  safeMode = false,
  onRecordTicket,
  onOpenAgent,
  onOpenUpload = null,
  voiceEnabled = false,
  multilingualEnabled = false,
  demoDraft,
  demoOutcome
}) {
  const [draftMessage, setDraftMessage] = useState(demoDraft || "");
  const [voiceLanguage, setVoiceLanguage] = useState("en");
  const [customerId, setCustomerId] = useState("");
  const [isSending, setIsSending] = useState(false);
  const [errorBanner, setErrorBanner] = useState("");
  const [latestOutcome, setLatestOutcome] = useState(demoOutcome || null);

  const maskedPreview = maskSensitiveTokens(draftMessage);
  const hasRedactedSecrets = draftMessage.length > 0 && maskedPreview !== draftMessage.slice(0, 500);

  async function handleSendSupportMessage(event) {
    event.preventDefault();
    const trimmed = draftMessage.trim();
    if (!trimmed) {
      setErrorBanner("Please describe what happened before sending.");
      return;
    }

      setErrorBanner("");
      setIsSending(true);
      try {
        const outcome = await routeCustomerMessage(trimmed, autoThreshold, customerId || null, voiceLanguage);
        setLatestOutcome(outcome);
        onRecordTicket(outcome);
      } catch (err) {
        // Clear any previous prediction so a failed send never shows a fake ticket.
        setLatestOutcome(null);
        setErrorBanner(
          err.message || "Message was NOT sent. Contact your bank directly; for fraud, call 1930."
        );
      } finally {
        setIsSending(false);
      }
  }

  async function handleOptionSelect(chosenIntent) {
    if (!latestOutcome?.helper_card?.message) return;
    setIsSending(true);
    setErrorBanner("");
    try {
      const cinfo = latestOutcome.helper_card?.collision_info;
      const updated = await submitClarifyingAnswer(latestOutcome.helper_card.message, chosenIntent, {
        customerId: customerId || null,
        language: voiceLanguage,
        askedQuestion: cinfo?.asked || latestOutcome.reply,
        confusedIntents: cinfo?.confused || null
      });
      setLatestOutcome(updated);
      onRecordTicket(updated);
    } catch (err) {
      setErrorBanner(err.message || "Could not confirm your selection.");
    } finally {
      setIsSending(false);
    }
  }

  return (
    <motion.section
      className="split-two"
      style={{ alignItems: "start" }}
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -10 }}
      transition={{ duration: 0.35 }}
    >
      <div style={{ display: "grid", gap: "20px" }}>
        <div>
          <span className="eyebrow-coral">Customer Support</span>
          <h2 className="hero-headline" style={{ fontSize: "clamp(1.9rem, 3.2vw, 2.7rem)", marginTop: "10px" }}>
            Calm help, <span className="script-coral">zero guesswork.</span>
          </h2>
          <p style={{ color: "var(--text-mid)", lineHeight: 1.6, marginTop: "10px" }}>
            Tell us what happened in plain words. Card numbers, PINs, and OTPs are automatically hidden as{" "}
            <span className="tabular-mono">****</span>.
          </p>
        </div>

        <div className="glass-card panel-pad" style={{ display: "grid", gap: "10px" }}>
          <span className="eyebrow-coral">Try Customer Scenarios</span>
          {SAMPLE_PERSONA_PROMPTS.map((persona) => (
            <motion.button
              key={persona.name}
              type="button"
              whileHover={{ y: -2, scale: 1.01 }}
              whileTap={{ scale: 0.98 }}
              className="ghost-btn"
              style={{ textAlign: "left", display: "flex", justifyContent: "space-between", alignItems: "center" }}
              onClick={() => {
                setDraftMessage(persona.message);
                setLatestOutcome(null);
              }}
            >
              <span>{persona.name}</span>
              <span style={{ color: "var(--text-low)", fontSize: "0.78rem" }}>{persona.tag}</span>
            </motion.button>
          ))}
        </div>
      </div>

      <div style={{ display: "grid", gap: "18px" }}>
        {(safeMode || latestOutcome?.safe_mode) && (
          <div
            role="status"
            style={{
              padding: "12px 16px",
              borderRadius: "12px",
              background: "rgba(245, 158, 11, 0.16)",
              border: "1px solid rgba(245, 158, 11, 0.45)",
              color: "#fde68a",
              fontWeight: 600,
              fontSize: "0.9rem"
            }}
          >
            Safe Mode: AI is off. A person will check your message.
          </div>
        )}
        <div className="glass-card panel-pad">
          <form onSubmit={handleSendSupportMessage} style={{ display: "grid", gap: "14px" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
              <label htmlFor="customerMessageBox" className="eyebrow-coral">
                Your Message
              </label>
              <div style={{ display: "flex", alignItems: "center", gap: "10px", flexWrap: "wrap" }}>
                <select
                  aria-label="Demo customer"
                  value={customerId}
                  onChange={(e) => setCustomerId(e.target.value)}
                  style={{
                    padding: "4px 8px",
                    borderRadius: "8px",
                    border: "1px solid var(--hairline-soft)",
                    background: "var(--surface-subcard)",
                    color: "var(--text-high)",
                    fontSize: "0.76rem"
                  }}
                >
                  <option value="">Customer: Anonymous</option>
                  <option value="Priya">Customer: Priya</option>
                  <option value="Arjun">Customer: Arjun</option>
                  <option value="Ramesh">Customer: Ramesh</option>
                </select>
                <span style={{ fontSize: "0.75rem", color: "var(--text-low)" }}>
                  AI assistant · <span className="tabular-mono">{draftMessage.length} / 500</span>
                </span>
              </div>
            </div>

            <textarea
              id="customerMessageBox"
              className="glass-textarea"
              rows={4}
              maxLength={500}
              value={draftMessage}
              onChange={(e) => setDraftMessage(e.target.value)}
              placeholder="Example: I sent money two hours ago and it has not arrived yet..."
            />

            <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: "12px" }}>
              <span style={{ fontSize: "0.82rem", color: hasRedactedSecrets ? "#ea7352" : "var(--text-low)" }}>
                {hasRedactedSecrets ? "Sensitive digits masked as ****" : "Privacy guard active"}
              </span>
              <div style={{ display: "flex", gap: "8px", flexWrap: "wrap", alignItems: "center" }}>
                {(voiceEnabled || multilingualEnabled) && (
                  <VoiceMicControl
                    language={voiceLanguage}
                    onLanguageChange={setVoiceLanguage}
                    showMic={voiceEnabled}
                    disabled={isSending}
                    onError={(msg) => setErrorBanner(msg)}
                    onTranscript={(text) =>
                      setDraftMessage((prev) => (prev.trim() ? `${prev.trim()} ${text}` : text).slice(0, 500))
                    }
                  />
                )}
                {onOpenUpload && (
                  <button
                    type="button"
                    className="ghost-btn"
                    disabled={isSending}
                    style={{ padding: "8px 14px", fontSize: "0.82rem" }}
                    onClick={onOpenUpload}
                  >
                    Upload File
                  </button>
                )}
                <button
                  type="button"
                  className="ghost-btn"
                  disabled={isSending}
                  style={{ padding: "8px 14px", fontSize: "0.82rem" }}
                  onClick={async () => {
                    setIsSending(true);
                    setErrorBanner("");
                    try {
                      const msg = draftMessage.trim() || "Customer requested a human specialist.";
                      const updated = await submitClarifyingAnswer(msg, "desk:Human");
                      setLatestOutcome(updated);
                      onRecordTicket(updated);
                    } catch (err) {
                      setLatestOutcome(null);
                      setErrorBanner(
                        err.message || "Message was NOT sent. Contact your bank directly; for fraud, call 1930."
                      );
                    } finally {
                      setIsSending(false);
                    }
                  }}
                >
                  Talk to a human
                </button>
                <motion.button
                type="submit"
                className="coral-pill-cta"
                disabled={isSending}
                whileHover={{ scale: 1.03 }}
                whileTap={{ scale: 0.97 }}
              >
                <span>{isSending ? "Routing..." : "Send to Support"}</span>
                <span aria-hidden="true">→</span>
              </motion.button>
              </div>
            </div>
          </form>

          {errorBanner && (
            <div role="alert" style={{ marginTop: "14px", padding: "12px 14px", borderRadius: "12px", background: "var(--grad-lane-red)", color: "#fecdd3" }}>
              {errorBanner}
            </div>
          )}
        </div>

        <AnimatePresence mode="wait">
          {latestOutcome && latestOutcome.lane === "question" && (
            <motion.div
              key="question-card"
              className="glass-card panel-pad risk-card-question"
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "12px", flexWrap: "wrap", gap: "8px" }}>
                <LaneBadge lane={latestOutcome.lane} />
                <span style={{ color: "#fde68a", fontSize: "0.84rem", fontWeight: 700 }}>
                  Quick Check Needed · Clarifying before routing
                </span>
              </div>
              <p style={{ fontSize: "1.06rem", lineHeight: 1.55, margin: "0 0 14px" }}>{latestOutcome.reply}</p>
              <div className="split-two" style={{ gap: "10px" }}>
                {(latestOutcome.options || []).map((opt) => (
                  <motion.button
                    key={opt.intent}
                    type="button"
                    whileHover={{ y: -2, scale: 1.02 }}
                    whileTap={{ scale: 0.97 }}
                    disabled={isSending}
                    onClick={() => handleOptionSelect(opt.intent)}
                    className="ghost-btn"
                    style={{ padding: "13px 15px", textAlign: "left", lineHeight: 1.4 }}
                  >
                    {opt.label}
                  </motion.button>
                ))}
              </div>
            </motion.div>
          )}

          {latestOutcome && latestOutcome.lane !== "question" && (() => {
            const lane = latestOutcome.lane || "human";
            const isRed = lane === "red";
            const isAuto = lane === "auto";
            const riskClass = isRed ? "risk-card-red" : isAuto ? "risk-card-auto" : "risk-card-human";
            const ringClass = isRed ? "ring-red" : isAuto ? "ring-auto" : "ring-human";
            const ringIcon = isRed ? "⚠" : isAuto ? "✓" : "↗";
            const arcColor = isRed ? "#fb7185" : isAuto ? "#34d399" : "#a5b4fc";
            const headline = isRed
              ? "High Risk Detected — Priority Protection"
              : isAuto
              ? "You’re all set!"
              : "Sent to a Human Specialist";

            return (
              <motion.div
                key={`all-set-${lane}-${latestOutcome.intent}`}
                className={`glass-card all-set-card ${riskClass}`}
                style={{ perspective: "900px" }}
                initial={{ opacity: 0, y: 14, scale: 0.97 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: -10 }}
                transition={{ duration: 0.35 }}
              >
                <svg viewBox="0 0 500 260" preserveAspectRatio="none" style={{ position: "absolute", inset: 0, width: "100%", height: "100%", pointerEvents: "none", opacity: 0.5 }} aria-hidden="true">
                  <motion.path
                    d="M -20 40 C 120 120, 180 210, 260 270"
                    fill="none"
                    stroke={arcColor}
                    strokeWidth="1.5"
                    initial={{ pathLength: 0 }}
                    animate={{ pathLength: 1 }}
                    transition={{ duration: 0.9, ease: "easeOut" }}
                  />
                  <motion.path
                    d="M 220 260 C 310 190, 410 155, 520 170"
                    fill="none"
                    stroke={arcColor}
                    strokeWidth="1.5"
                    initial={{ pathLength: 0 }}
                    animate={{ pathLength: 1 }}
                    transition={{ duration: 0.9, delay: 0.15, ease: "easeOut" }}
                  />
                </svg>

                <motion.div
                  className={`all-set-ring ${ringClass}`}
                  aria-hidden="true"
                  initial={{ rotateY: -95, scale: 0.7 }}
                  animate={{ rotateY: 0, scale: 1 }}
                  transition={{ type: "spring", stiffness: 200, damping: 18 }}
                >
                  {ringIcon}
                </motion.div>

                <LaneBadge lane={lane} />
                <h3 className="hero-headline" style={{ fontSize: "1.75rem" }}>{headline}</h3>

                {isRed && (
                  <div
                    role="alert"
                    style={{
                      padding: "10px 16px",
                      borderRadius: "12px",
                      background: "rgba(244, 63, 94, 0.2)",
                      border: "1px solid rgba(254, 205, 211, 0.35)",
                      color: "#ffe4e6",
                      fontSize: "0.88rem",
                      fontWeight: 700,
                      maxWidth: "460px"
                    }}
                  >
                    High Risk Alert: Escalated to Fraud &amp; Security (+10 Harm Points Prevented). Do not share any PIN or OTP.
                  </div>
                )}

                <p style={{ color: "var(--text-mid)", maxWidth: "440px", lineHeight: 1.55, margin: 0 }}>
                  {latestOutcome.reply}
                </p>
              <div className="tabular-mono" style={{ fontSize: "0.78rem", color: "var(--text-low)" }}>
                Desk: {latestOutcome.desk} · Masked: {latestOutcome.helper_card?.message}
                {latestOutcome.repeat && ` · Case ${latestOutcome.repeat.case_id} (Contact #${latestOutcome.repeat.contact_count})`}
              </div>

              {latestOutcome.lane === "red" && latestOutcome.protection && (
                <ProtectionClockCard initialProtection={latestOutcome.protection} />
              )}

              <div style={{ display: "flex", flexWrap: "wrap", gap: "12px", justifyContent: "center", marginTop: "4px" }}>
                <motion.button
                  type="button"
                  className="coral-pill-cta"
                  whileHover={{ scale: 1.03 }}
                  whileTap={{ scale: 0.97 }}
                  onClick={() => {
                    setDraftMessage("");
                    setLatestOutcome(null);
                  }}
                >
                  <span>Send Another Request</span>
                  <span aria-hidden="true">→</span>
                </motion.button>
                {onOpenAgent && (
                  <motion.button
                    type="button"
                    className="ghost-btn"
                    whileHover={{ y: -2 }}
                    whileTap={{ scale: 0.97 }}
                    onClick={onOpenAgent}
                  >
                    Inspect in Agent Console →
                  </motion.button>
                )}
              </div>
              </motion.div>
            );
          })()}
        </AnimatePresence>
      </div>
    </motion.section>
  );
}
