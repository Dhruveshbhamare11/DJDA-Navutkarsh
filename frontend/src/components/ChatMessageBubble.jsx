import { LaneBadge } from "./LaneBadge.jsx";
import { ProtectionClockCard } from "./ProtectionClockCard.jsx";

function splitGuidanceFromReply(text) {
  for (const marker of ["What to do right now:", "Quick check:", "Helpful tip:"]) {
    const idx = text.indexOf(marker);
    if (idx > 0) {
      return {
        main: text.slice(0, idx).trim(),
        tipLabel: marker.replace(":", ""),
        tipBody: text.slice(idx + marker.length).trim()
      };
    }
  }
  return { main: text, tipLabel: null, tipBody: null };
}

function getRiskCardClass(out) {
  if (!out || out.smalltalk) return "";
  if (out.lane === "red") return "risk-card-red";
  if (out.lane === "auto") return "risk-card-auto";
  if (out.lane === "question") return "risk-card-question";
  return "risk-card-human";
}

/**
 * Renders one user or assistant bubble inside the Customer Support AI chat thread,
 * styled with risk-adaptive glass colors for final routing outcomes.
 */
export function ChatMessageBubble({
  item,
  isLatest,
  isSending,
  onSelectOption,
  onFollowUp,
  onRequestHuman
}) {
  if (item.role === "user") {
    return (
      <div style={{ justifySelf: "end", maxWidth: "85%", display: "grid", gap: "4px" }}>
        <div
          style={{
            padding: "10px 14px",
            borderRadius: "14px 14px 4px 14px",
            background: "rgba(234, 115, 82, 0.18)",
            border: "1px solid rgba(234, 115, 82, 0.35)",
            color: "var(--text-high)",
            fontSize: "0.95rem",
            lineHeight: 1.5
          }}
        >
          {item.text}
        </div>
        <span style={{ justifySelf: "end", fontSize: "0.68rem", color: "var(--text-low)" }}>{item.time}</span>
      </div>
    );
  }

  const out = item.outcome;
  const parsed = splitGuidanceFromReply(item.text);
  const riskClass = getRiskCardClass(out);
  const showFollowups =
    isLatest && !out?.smalltalk && out?.lane !== "question" && (!out?.options || out.options.length === 0);

  return (
    <div
      className={riskClass}
      style={{
        justifySelf: "start",
        width: "100%",
        padding: "14px 16px",
        borderRadius: "14px 14px 14px 4px",
        background: "var(--surface-subcard)",
        border: "1px solid var(--hairline-soft)",
        display: "grid",
        gap: "10px"
      }}
    >
      {!out?.smalltalk && out?.lane && out?.lane !== "question" && (
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
          <LaneBadge lane={out.lane} />
          <span className="tabular-mono" style={{ fontSize: "0.75rem", color: "var(--text-low)" }}>
            {out.desk}
            {out.repeat && ` · Case ${out.repeat.case_id} (#${out.repeat.contact_count})`}
          </span>
        </div>
      )}

      {out?.lane === "red" && (
        <div
          role="alert"
          style={{
            padding: "8px 12px",
            borderRadius: "10px",
            background: "rgba(244, 63, 94, 0.18)",
            border: "1px solid rgba(254, 205, 211, 0.35)",
            color: "#ffe4e6",
            fontSize: "0.84rem",
            fontWeight: 700
          }}
        >
          High Risk Alert: Escalated to Fraud &amp; Security (+10 Harm Points Prevented). Do not share any PIN or OTP.
        </div>
      )}

      <p style={{ margin: 0, fontSize: "0.96rem", lineHeight: 1.55, color: "var(--text-high)" }}>{parsed.main}</p>

      {parsed.tipBody && (
        <div
          style={{
            padding: "10px 12px",
            borderRadius: "10px",
            background: "rgba(234, 115, 82, 0.08)",
            borderLeft: "3px solid #ea7352",
            fontSize: "0.86rem",
            lineHeight: 1.5,
            color: "var(--text-mid)"
          }}
        >
          <strong style={{ color: "var(--text-high)" }}>{parsed.tipLabel}:</strong> {parsed.tipBody}
        </div>
      )}

      {isLatest && Array.isArray(out?.options) && out.options.length > 0 && (
        <div className="split-two" style={{ gap: "8px" }}>
          {out.options.map((opt) => (
            <button
              key={opt.intent}
              type="button"
              disabled={isSending}
              onClick={() => onSelectOption(out, opt)}
              className="ghost-btn"
              style={{ padding: "10px 12px", textAlign: "left", fontSize: "0.84rem", lineHeight: 1.35 }}
            >
              {opt.label}
            </button>
          ))}
        </div>
      )}

      {showFollowups && (
        <div style={{ display: "flex", flexWrap: "wrap", gap: "8px" }}>
          <button
            type="button"
            disabled={isSending}
            className="ghost-btn"
            style={{ padding: "6px 10px", fontSize: "0.76rem" }}
            onClick={() => onFollowUp("Still not working")}
          >
            Still not working
          </button>
          <button
            type="button"
            disabled={isSending}
            className="ghost-btn"
            style={{ padding: "6px 10px", fontSize: "0.76rem" }}
            onClick={onRequestHuman}
          >
            Connect to specialist
          </button>
        </div>
      )}

      {out?.lane === "red" && out?.protection && <ProtectionClockCard initialProtection={out.protection} />}
    </div>
  );
}
