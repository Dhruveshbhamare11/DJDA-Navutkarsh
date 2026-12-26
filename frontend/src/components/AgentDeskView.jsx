import { useState } from "react";
import { motion } from "framer-motion";
import {
  resolveCase,
  routeCustomerMessage,
  splitCase,
  submitWrongAnswerFeedback
} from "../services/triageApi.js";
import { LaneBadge } from "./LaneBadge.jsx";
import { PulseDot } from "./PulseDot.jsx";

const TRIGGER_WORDS = ["stolen", "fraud", "hacked", "scam", "someone used", "not working", "transfer"];

/**
 * 3-Column Agent Console with 3D queue hover lift, Red Alert sonar pulse,
 * animated Top-3 probability bars, and "Why & Flip It" counterfactual tester.
 */
export function AgentDeskView({ tickets, intentCatalog }) {
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [isCorrecting, setIsCorrecting] = useState(false);
  const [selectedIntent, setSelectedIntent] = useState(intentCatalog[0]?.intent || "compromised_card");
  const [feedbackNotice, setFeedbackNotice] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const [flippedPreview, setFlippedPreview] = useState(null);
  const [caseStatusNote, setCaseStatusNote] = useState("");

  const prioritizedTickets = [...tickets].sort((a, b) => {
    const rank = (t) => (t.lane === "red" ? 0 : t.repeat?.escalate ? 1 : t.helper_card?.urgency === "high" ? 2 : 3);
    return rank(a) - rank(b);
  });

  const activeTicket = prioritizedTickets[selectedIdx] || prioritizedTickets[0] || null;
  const activeCard = activeTicket?.helper_card || {};
  const msgLower = (activeCard.message || "").toLowerCase();
  const matchedTriggers = TRIGGER_WORDS.filter((w) => msgLower.includes(w));

  async function handleSaveCorrection() {
    if (!activeTicket) return;
    setIsSaving(true);
    setFeedbackNotice("");
    try {
      const result = await submitWrongAnswerFeedback(activeCard.message || "", selectedIntent);
      setFeedbackNotice(
        `Saved correction "${selectedIntent}"${result.isSample ? " (SAMPLE)" : ""}.`
      );
      setIsCorrecting(false);
    } catch (err) {
      setFeedbackNotice(err.message || "Failed to save correction.");
    } finally {
      setIsSaving(false);
    }
  }

  async function handleFlipWord(trigger) {
    if (!activeCard.message) return;
    const regex = new RegExp(trigger, "gi");
    const altered = activeCard.message.replace(regex, "checked").trim();
    const res = await routeCustomerMessage(altered, 0.9);
    setFlippedPreview({ removed: trigger, altered, lane: res.lane, desk: res.desk });
  }

  return (
    <motion.section
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -10 }}
      transition={{ duration: 0.35 }}
      style={{ display: "grid", gap: "18px" }}
    >
      {feedbackNotice && (
        <div role="status" className="glass-card" style={{ padding: "12px 18px", background: "var(--grad-lane-auto)", color: "#10b981", fontWeight: 700 }}>
          {feedbackNotice}
        </div>
      )}

      {prioritizedTickets.length === 0 ? (
        <div className="glass-card panel-pad" style={{ color: "var(--text-mid)" }}>
          Customer Queue (0) — Send a message in Customer Chat to inspect its 3-column Agent Console dossier here.
        </div>
      ) : (
        <div className={`glass-card agent-three-col ${activeTicket?.lane === "red" ? "risk-card-red" : activeTicket?.lane === "question" ? "risk-card-question" : activeTicket?.lane === "auto" ? "risk-card-auto" : "risk-card-human"}`}>
          {/* Left Column: Customer Queue */}
          <aside className="agent-col-left" style={{ perspective: "900px" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "4px" }}>
              <span style={{ fontWeight: 700, fontSize: "0.94rem" }}>
                Customer Queue ({prioritizedTickets.length})
              </span>
              {prioritizedTickets.some((t) => t.lane === "red") && (
                <span style={{ display: "inline-flex", alignItems: "center", gap: "6px", padding: "3px 9px", borderRadius: "999px", background: "rgba(234,115,82,0.22)", border: "1px solid rgba(234,115,82,0.45)", color: "#ea7352", fontSize: "0.7rem", fontWeight: 700 }}>
                  <PulseDot color="#ea7352" size={6} />
                  High Risk
                </span>
              )}
            </div>

            {prioritizedTickets.map((ticket, index) => (
              <motion.button
                key={`${index}-${ticket.intent}`}
                type="button"
                whileHover={{ y: -2, rotateX: 3 }}
                whileTap={{ scale: 0.98 }}
                onClick={() => {
                  setSelectedIdx(index);
                  setIsCorrecting(false);
                  setFlippedPreview(null);
                }}
                className={`queue-item ${index === selectedIdx ? "is-selected" : ""}`}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "6px", marginBottom: "6px" }}>
                  <span style={{ fontWeight: 700, fontSize: "0.88rem" }}>{ticket.desk}</span>
                  <span className="tabular-mono" style={{ fontSize: "0.72rem", color: ticket.lane === "red" ? "#ea7352" : "var(--text-low)" }}>
                    {ticket.lane.toUpperCase()}
                  </span>
                </div>
                <div style={{ fontSize: "0.82rem", color: "var(--text-mid)", lineHeight: 1.4 }}>
                  {ticket.helper_card?.message?.slice(0, 62)}
                  {(ticket.helper_card?.message?.length || 0) > 62 ? "…" : ""}
                </div>
              </motion.button>
            ))}
          </aside>

          {/* Center Column: Conversation, Why & Flip It, Suggested Action */}
          <div className="agent-col-center">
            <div style={{ display: "grid", gap: "16px" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", paddingBottom: "12px", borderBottom: "1px solid var(--hairline-soft)", flexWrap: "wrap", gap: "10px" }}>
                <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                  <span style={{ width: "30px", height: "30px", borderRadius: "999px", background: "var(--surface-bubble)", display: "grid", placeItems: "center", fontSize: "0.82rem" }}>
                    👤
                  </span>
                  <span style={{ fontWeight: 700 }}>{activeTicket.desk}</span>
                  <LaneBadge lane={activeTicket.lane} />
                </div>
                <button type="button" className="ghost-btn" onClick={() => setIsCorrecting((p) => !p)}>
                  {isCorrecting ? "Close" : "Wrong answer?"}
                </button>
              </div>

              <div className="chat-bubble-dark">
                <div style={{ fontSize: "0.72rem", color: "var(--text-low)", marginBottom: "4px" }}>CUSTOMER (MASKED)</div>
                {activeCard.message}
              </div>

              <div style={{ display: "flex", gap: "10px", alignItems: "flex-start" }}>
                <svg width="22" height="22" viewBox="0 0 24 24" fill="#ea7352" style={{ flexShrink: 0, marginTop: "6px" }} aria-hidden="true">
                  <path d="M12 2L14.6 9.4L22 12L14.6 14.6L12 22L9.4 14.6L2 12L9.4 9.4L12 2Z" />
                </svg>
                <div className="chat-bubble-reply" style={{ flex: 1 }}>
                  <div style={{ fontSize: "0.72rem", color: "#ea7352", fontWeight: 700, marginBottom: "4px" }}>INTENTFIT REPLY</div>
                  {activeTicket.reply}
                </div>
              </div>

              {activeCard.original_message && (
                <div style={{ padding: "8px 10px", borderRadius: "10px", background: "var(--surface-subcard)", fontSize: "0.78rem", color: "var(--text-mid)", display: "grid", gap: "3px" }}>
                  <div><strong>Original ({activeCard.language || "hi/mr"}):</strong> {activeCard.original_message}</div>
                  <div>
                    <strong>English translation:</strong>{" "}
                    {activeCard.translated_message || "Unavailable (routed safely to human review)"}
                  </div>
                </div>
              )}

              {activeCard.collision_info && (
                <div style={{ padding: "8px 10px", borderRadius: "10px", background: "var(--surface-subcard)", fontSize: "0.78rem", color: "var(--text-mid)", display: "grid", gap: "3px" }}>
                  <div><strong>Confused:</strong> {(activeCard.collision_info.confused || []).join(" vs ")}</div>
                  {activeCard.collision_info.asked && <div><strong>Asked:</strong> {activeCard.collision_info.asked}</div>}
                  {activeCard.collision_info.picked && <div><strong>Customer picked:</strong> {activeCard.collision_info.picked}</div>}
                </div>
              )}

              {activeTicket.repeat && (
                <div style={{ padding: "10px 12px", borderRadius: "10px", background: "rgba(245, 158, 11, 0.12)", border: "1px solid rgba(245, 158, 11, 0.35)", fontSize: "0.78rem", display: "grid", gap: "6px" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
                    <strong>
                      {activeTicket.repeat.escalate ? "Escalated Repeat Case" : "Repeat Contact"} · {activeTicket.repeat.case_id} (#{activeTicket.repeat.contact_count})
                    </strong>
                    <div style={{ display: "flex", gap: "6px" }}>
                      <button
                        type="button"
                        className="ghost-btn"
                        style={{ padding: "3px 8px", fontSize: "0.72rem" }}
                        onClick={async () => {
                          try {
                            await resolveCase(activeTicket.repeat.case_id);
                            setCaseStatusNote(`Case ${activeTicket.repeat.case_id} marked Resolved.`);
                          } catch (err) {
                            setCaseStatusNote(err.message || "Could not resolve case.");
                          }
                        }}
                      >
                        Resolved
                      </button>
                      <button
                        type="button"
                        className="ghost-btn"
                        style={{ padding: "3px 8px", fontSize: "0.72rem" }}
                        onClick={async () => {
                          try {
                            const res = await splitCase(activeTicket.repeat.case_id);
                            setCaseStatusNote(`Moved to new case ${res.case_id}.`);
                          } catch (err) {
                            setCaseStatusNote(err.message || "Could not split case.");
                          }
                        }}
                      >
                        Not the same issue
                      </button>
                    </div>
                  </div>
                  <ul style={{ margin: 0, paddingLeft: "16px", color: "var(--text-mid)" }}>
                    {(activeTicket.repeat.history || []).map((h, hi) => (
                      <li key={hi}>{h}</li>
                    ))}
                  </ul>
                  {caseStatusNote && <div style={{ color: "#10b981" }}>{caseStatusNote}</div>}
                </div>
              )}

              {/* Why & Flip It Counterfactual Explainer */}
              <div style={{ padding: "12px 14px", borderRadius: "14px", background: "var(--surface-subcard)", border: "1px solid var(--hairline-soft)", display: "grid", gap: "8px" }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "8px" }}>
                  <span style={{ fontSize: "0.76rem", fontWeight: 700, color: "#ea7352", letterSpacing: "0.06em" }}>
                    WHY &amp; FLIP IT
                  </span>
                  <span style={{ fontSize: "0.76rem", color: "var(--text-low)" }}>
                    Click a signal word to flip the lane
                  </span>
                </div>

                <div style={{ display: "flex", flexWrap: "wrap", gap: "6px" }}>
                  {matchedTriggers.length > 0 ? (
                    matchedTriggers.map((word) => (
                      <button
                        key={word}
                        type="button"
                        className="ghost-btn"
                        style={{ padding: "5px 10px", fontSize: "0.76rem" }}
                        onClick={() => handleFlipWord(word)}
                      >
                        Flip “{word}” ⇄
                      </button>
                    ))
                  ) : (
                    <span style={{ fontSize: "0.78rem", color: "var(--text-mid)" }}>
                      Driven by overall intent confidence ({Math.round((activeCard.desk_confidence || 0) * 100)}%).
                    </span>
                  )}
                </div>

                {flippedPreview && (
                  <div style={{ fontSize: "0.8rem", color: "var(--text-mid)", paddingTop: "6px", borderTop: "1px solid var(--hairline-soft)" }}>
                    Without “<strong>{flippedPreview.removed}</strong>” → flips to{" "}
                    <strong style={{ color: "#10b981" }}>{flippedPreview.lane.toUpperCase()}</strong> ({flippedPreview.desk})
                  </div>
                )}
              </div>
            </div>

            <div style={{ display: "grid", gap: "10px" }}>
              <div style={{ fontSize: "0.78rem", color: "var(--text-low)", fontWeight: 600 }}>Suggested Action</div>
              <div className="next-action-card">
                <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                  <span aria-hidden="true">🎧</span>
                  <div>
                    <div style={{ fontWeight: 700, fontSize: "0.9rem" }}>Route to {activeTicket.desk}</div>
                    <div style={{ fontSize: "0.78rem", color: "var(--text-low)" }}>{activeCard.reason}</div>
                  </div>
                </div>
                <motion.button
                  type="button"
                  whileHover={{ scale: 1.03 }}
                  whileTap={{ scale: 0.97 }}
                  className="coral-pill-cta"
                  style={{ padding: "9px 16px", fontSize: "0.82rem" }}
                  onClick={() => setIsCorrecting((p) => !p)}
                >
                  <span>{isCorrecting ? "Cancel" : "Correct Label"}</span>
                  <span aria-hidden="true">→</span>
                </motion.button>
              </div>

              {isCorrecting && (
                <div style={{ display: "flex", flexWrap: "wrap", gap: "10px", paddingTop: "8px" }}>
                  <select
                    className="glass-textarea"
                    style={{ flex: "1 1 220px", padding: "9px 12px" }}
                    value={selectedIntent}
                    onChange={(e) => setSelectedIntent(e.target.value)}
                    aria-label="Select correct intent"
                  >
                    {intentCatalog.map((item) => (
                      <option key={item.intent} value={item.intent}>
                        {item.intent} ({item.desk})
                      </option>
                    ))}
                  </select>
                  <button type="button" className="coral-pill-cta" disabled={isSaving} onClick={handleSaveCorrection}>
                    {isSaving ? "Saving..." : "Save"}
                  </button>
                </div>
              )}
            </div>
          </div>

          {/* Right Column: Customer Context Dossier */}
          <aside className="agent-col-right">
            <div style={{ fontWeight: 700, fontSize: "0.94rem", paddingBottom: "10px", borderBottom: "1px solid var(--hairline-soft)" }}>
              Customer Context
            </div>

            <div>
              <div style={{ fontSize: "0.75rem", color: "var(--text-low)" }}>Intent</div>
              <div className="tabular-mono" style={{ fontWeight: 700, fontSize: "0.92rem", marginTop: "3px" }}>
                {activeTicket.intent}
              </div>
            </div>

            <div>
              <div style={{ fontSize: "0.75rem", color: "var(--text-low)" }}>Urgency</div>
              <div style={{ fontWeight: 700, fontSize: "0.95rem", marginTop: "3px", color: activeCard.urgency === "high" ? "#ea7352" : "#10b981" }}>
                {(activeCard.urgency || "normal").toUpperCase()}
              </div>
            </div>

            <div>
              <div style={{ fontSize: "0.75rem", color: "var(--text-low)" }}>Desk Confidence</div>
              <div className="tabular-mono" style={{ fontWeight: 700, fontSize: "0.95rem", marginTop: "3px" }}>
                {Math.round((activeCard.desk_confidence || 0) * 100)}% · Shortlist {activeCard.shortlist_size ?? 1}
              </div>
            </div>

            <div style={{ display: "grid", gap: "8px" }}>
              <div style={{ fontSize: "0.75rem", color: "var(--text-low)" }}>Top 3 Candidates</div>
              {(activeCard.top3 || []).map((item, barIdx) => {
                const pct = Math.round((item.prob || 0) * 100);
                return (
                  <div key={`${selectedIdx}-${item.intent}`} style={{ display: "grid", gap: "4px" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.76rem" }}>
                      <span className="tabular-mono" style={{ overflow: "hidden", textOverflow: "ellipsis" }}>{item.intent}</span>
                      <span className="tabular-mono" style={{ color: "#ea7352", fontWeight: 700 }}>{pct}%</span>
                    </div>
                    <div style={{ height: "6px", borderRadius: "999px", background: "var(--surface-subcard)", overflow: "hidden" }}>
                      <motion.div
                        initial={{ width: 0 }}
                        animate={{ width: `${pct}%` }}
                        transition={{ duration: 0.55, delay: barIdx * 0.08, ease: [0.22, 1, 0.36, 1] }}
                        style={{ height: "100%", borderRadius: "999px", background: "var(--grad-coral)" }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          </aside>
        </div>
      )}
    </motion.section>
  );
}
