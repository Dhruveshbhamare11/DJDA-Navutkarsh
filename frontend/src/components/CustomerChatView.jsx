import { useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";
import { SAMPLE_PERSONA_PROMPTS } from "../data/sampleData.js";
import { maskSensitiveTokens } from "../utils/maskSecrets.js";
import { routeCustomerMessage, submitClarifyingAnswer } from "../services/triageApi.js";
import { VoiceMicControl } from "./VoiceMicControl.jsx";
import { ChatMessageBubble } from "./ChatMessageBubble.jsx";

const BANKING_QUICK_ACTIONS = [
  { label: "Track my card", message: "My physical card has not arrived yet" },
  { label: "Transfer delayed", message: "I sent money to my sister and it has not arrived" },
  { label: "Top-up failed", message: "My top up failed just now" },
  { label: "ATM cash issue", message: "ATM gave me the wrong amount of cash" },
  { label: "Lost / stolen card", message: "Someone stole my card and used it" },
  { label: "Exchange rate", message: "What exchange rate and fee apply to my card payment?" }
];

/**
 * YONO-style Banking AI Assistant Chatbox.
 * Supports Enter-to-send, quick banking service chips, typing indicator,
 * structured tip callouts, multi-turn follow-ups, and full safety-lane integration.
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
  const [chatHistory, setChatHistory] = useState(() =>
    demoOutcome ? [{ id: "demo-1", role: "assistant", text: demoOutcome.reply, outcome: demoOutcome, time: "Just now" }] : []
  );
  const threadEndRef = useRef(null);

  useEffect(() => {
    if (demoOutcome) {
      setChatHistory([{ id: `demo-${Date.now()}`, role: "assistant", text: demoOutcome.reply, outcome: demoOutcome, time: "Just now" }]);
    }
  }, [demoOutcome]);

  useEffect(() => {
    if (typeof threadEndRef.current?.scrollIntoView === "function") {
      threadEndRef.current.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  }, [chatHistory, isSending]);

  const maskedPreview = maskSensitiveTokens(draftMessage);
  const hasRedactedSecrets = draftMessage.length > 0 && maskedPreview !== draftMessage.slice(0, 500);
  const latestAssistant = [...chatHistory].reverse().find((item) => item.role === "assistant")?.outcome || null;

  function appendTurn(userText, outcome) {
    const stamp = Date.now();
    const nowLabel = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    setChatHistory((prev) => [
      ...prev,
      { id: `u-${stamp}`, role: "user", text: maskSensitiveTokens(userText), outcome: null, time: nowLabel },
      { id: `a-${stamp}`, role: "assistant", text: outcome.reply, outcome, time: nowLabel }
    ]);
  }

  async function sendText(rawText) {
    const trimmed = rawText.trim();
    if (!trimmed) {
      setErrorBanner("Please describe what happened before sending.");
      return;
    }
    setErrorBanner("");
    setIsSending(true);
    try {
      const ctx =
        latestAssistant && !latestAssistant.smalltalk && latestAssistant.intent !== "unknown"
          ? { lastIntent: latestAssistant.intent, lastDesk: latestAssistant.desk }
          : null;
      const outcome = await routeCustomerMessage(trimmed, autoThreshold, customerId || null, voiceLanguage, ctx);
      appendTurn(trimmed, outcome);
      onRecordTicket(outcome);
      setDraftMessage("");
    } catch (err) {
      setErrorBanner(err.message || "Message was NOT sent. Contact your bank directly; for fraud, call 1930.");
    } finally {
      setIsSending(false);
    }
  }

  async function handleOptionSelect(sourceOutcome, opt) {
    const sourceMessage = sourceOutcome?.helper_card?.message;
    if (!sourceMessage || isSending) return;
    setIsSending(true);
    setErrorBanner("");
    try {
      const cinfo = sourceOutcome.helper_card?.collision_info;
      const updated = await submitClarifyingAnswer(sourceMessage, opt.intent, {
        customerId: customerId || null,
        language: voiceLanguage,
        askedQuestion: cinfo?.asked || sourceOutcome.reply,
        confusedIntents: cinfo?.confused || null
      });
      appendTurn(opt.label, updated);
      onRecordTicket(updated);
    } catch (err) {
      setErrorBanner(err.message || "Could not confirm your selection.");
    } finally {
      setIsSending(false);
    }
  }

  async function handleRequestHuman() {
    if (isSending) return;
    setIsSending(true);
    setErrorBanner("");
    try {
      const msg = draftMessage.trim() || "Customer requested a human specialist.";
      const updated = await submitClarifyingAnswer(msg, "desk:Human", { customerId: customerId || null });
      appendTurn(msg, updated);
      onRecordTicket(updated);
      setDraftMessage("");
    } catch (err) {
      setErrorBanner(err.message || "Message was NOT sent. Contact your bank directly; for fraud, call 1930.");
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
          <span className="eyebrow-coral">Customer Support AI</span>
          <h2 className="hero-headline" style={{ fontSize: "clamp(1.9rem, 3.2vw, 2.7rem)", marginTop: "10px" }}>
            Instant banking help, <span className="script-coral">safety first.</span>
          </h2>
          <p style={{ color: "var(--text-mid)", lineHeight: 1.6, marginTop: "10px" }}>
            Ask about cards, transfers, top-ups, ATMs, or suspicious activity. Secrets are masked automatically as{" "}
            <span className="tabular-mono">****</span>.
          </p>
        </div>

        <div className="glass-card panel-pad" style={{ display: "grid", gap: "10px" }}>
          <span className="eyebrow-coral">Quick Banking Services</span>
          <div style={{ display: "flex", flexWrap: "wrap", gap: "8px" }}>
            {BANKING_QUICK_ACTIONS.map((action) => (
              <button
                key={action.label}
                type="button"
                disabled={isSending}
                className="ghost-btn"
                style={{ padding: "7px 12px", fontSize: "0.8rem" }}
                onClick={() => sendText(action.message)}
              >
                {action.label}
              </button>
            ))}
          </div>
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
              onClick={() => setDraftMessage(persona.message)}
            >
              <span>{persona.name}</span>
              <span style={{ color: "var(--text-low)", fontSize: "0.78rem" }}>{persona.tag}</span>
            </motion.button>
          ))}
        </div>
      </div>

      <div style={{ display: "grid", gap: "16px" }}>
        {(safeMode || latestAssistant?.safe_mode) && (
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

        <div className="glass-card panel-pad" style={{ display: "grid", gap: "14px" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap", borderBottom: "1px solid var(--hairline-soft)", paddingBottom: "10px" }}>
            <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
              <span
                aria-hidden="true"
                style={{
                  width: "30px",
                  height: "30px",
                  borderRadius: "50%",
                  background: "var(--grad-coral, linear-gradient(135deg, #ea7352, #f59e0b))",
                  display: "inline-flex",
                  alignItems: "center",
                  justifyContent: "center",
                  color: "#fff",
                  fontWeight: 700,
                  fontSize: "0.82rem"
                }}
              >
                AI
              </span>
              <div>
                <div style={{ fontWeight: 700, fontSize: "0.92rem", color: "var(--text-high)" }}>IntentFit Banking Assistant</div>
                <div style={{ fontSize: "0.73rem", color: "var(--text-low)" }}>Online · Instant answers & fraud shield</div>
              </div>
            </div>
            <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
              {chatHistory.length > 0 && (
                <button type="button" className="ghost-btn" style={{ padding: "5px 10px", fontSize: "0.76rem" }} onClick={() => { setChatHistory([]); setErrorBanner(""); }}>
                  New chat
                </button>
              )}
              {onOpenAgent && (
                <button type="button" className="ghost-btn" style={{ padding: "5px 10px", fontSize: "0.76rem" }} onClick={onOpenAgent}>
                  Agent Console →
                </button>
              )}
            </div>
          </div>

          <div aria-live="polite" style={{ display: "grid", gap: "12px", maxHeight: "390px", overflowY: "auto", paddingRight: "4px" }}>
            {chatHistory.length === 0 ? (
              <div style={{ padding: "14px 16px", borderRadius: "14px", background: "var(--surface-subcard)", border: "1px solid var(--hairline-soft)", color: "var(--text-mid)", fontSize: "0.95rem", lineHeight: 1.55 }}>
                Namaste! I’m your IntentFit banking assistant. Tap a quick service on the left or type your question below.
              </div>
            ) : (
              chatHistory.map((item, idx) => (
                <ChatMessageBubble
                  key={item.id}
                  item={item}
                  isLatest={idx === chatHistory.length - 1}
                  isSending={isSending}
                  onSelectOption={handleOptionSelect}
                  onFollowUp={sendText}
                  onRequestHuman={handleRequestHuman}
                />
              ))
            )}

            {isSending && (
              <div style={{ justifySelf: "start", padding: "10px 14px", borderRadius: "14px", background: "var(--surface-subcard)", border: "1px solid var(--hairline-soft)", color: "var(--text-low)", fontSize: "0.86rem" }}>
                IntentFit Assistant is typing...
              </div>
            )}
            <div ref={threadEndRef} />
          </div>

          <form onSubmit={(e) => { e.preventDefault(); sendText(draftMessage); }} style={{ display: "grid", gap: "10px", borderTop: "1px solid var(--hairline-soft)", paddingTop: "12px" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
              <label htmlFor="customerMessageBox" className="eyebrow-coral">Your Message</label>
              <div style={{ display: "flex", alignItems: "center", gap: "10px", flexWrap: "wrap" }}>
                <select
                  aria-label="Demo customer"
                  value={customerId}
                  onChange={(e) => setCustomerId(e.target.value)}
                  style={{ padding: "4px 8px", borderRadius: "8px", border: "1px solid var(--hairline-soft)", background: "var(--surface-subcard)", color: "var(--text-high)", fontSize: "0.76rem" }}
                >
                  <option value="">Customer: Anonymous</option>
                  <option value="Priya">Customer: Priya</option>
                  <option value="Arjun">Customer: Arjun</option>
                  <option value="Ramesh">Customer: Ramesh</option>
                </select>
                <span style={{ fontSize: "0.75rem", color: "var(--text-low)" }}>
                  Enter to send · <span className="tabular-mono">{draftMessage.length} / 500</span>
                </span>
              </div>
            </div>

            <textarea
              id="customerMessageBox"
              className="glass-textarea"
              rows={3}
              maxLength={500}
              value={draftMessage}
              onChange={(e) => setDraftMessage(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  sendText(draftMessage);
                }
              }}
              placeholder="Ask a question or describe what happened..."
            />

            <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: "10px" }}>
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
                <button type="button" className="ghost-btn" disabled={isSending} style={{ padding: "8px 14px", fontSize: "0.82rem" }} onClick={handleRequestHuman}>
                  Talk to a human
                </button>
                <motion.button type="submit" className="coral-pill-cta" disabled={isSending} whileHover={{ scale: 1.03 }} whileTap={{ scale: 0.97 }}>
                  <span>{isSending ? "Thinking..." : "Send to Support"}</span>
                  <span aria-hidden="true">→</span>
                </motion.button>
              </div>
            </div>
          </form>

          {errorBanner && (
            <div role="alert" style={{ padding: "12px 14px", borderRadius: "12px", background: "var(--grad-lane-red)", color: "#fecdd3" }}>
              {errorBanner}
            </div>
          )}
        </div>
      </div>
    </motion.section>
  );
}
