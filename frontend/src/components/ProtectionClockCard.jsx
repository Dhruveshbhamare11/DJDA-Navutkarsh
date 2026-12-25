import { useState } from "react";
import { calculateProtection } from "../services/triageApi.js";

/**
 * Protection Clock card shown ONLY when lane === "red".
 * Asks two simple dates, computes RBI reporting deadline & steps,
 * and always displays the required disclaimer.
 */
export function ProtectionClockCard({ initialProtection }) {
  const [txDate, setTxDate] = useState("");
  const [alertDate, setAlertDate] = useState("");
  const [protection, setProtection] = useState(initialProtection || null);
  const [isChecking, setIsChecking] = useState(false);

  async function handleEstimate(nextTx, nextAlert) {
    setIsChecking(true);
    try {
      const updated = await calculateProtection(nextTx, nextAlert);
      setProtection(updated);
    } catch {
      // Keep current estimate if request fails.
    } finally {
      setIsChecking(false);
    }
  }

  if (!protection) return null;

  return (
    <div
      style={{
        width: "100%",
        textAlign: "left",
        padding: "16px",
        borderRadius: "14px",
        background: "rgba(244, 63, 94, 0.1)",
        border: "1px solid rgba(244, 63, 94, 0.35)",
        display: "grid",
        gap: "12px"
      }}
    >
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
        <span className="eyebrow-coral">Protection Clock</span>
        <strong className="tabular-mono" style={{ fontSize: "0.9rem", color: "#fecdd3" }}>
          {isChecking ? "Calculating..." : protection.headline}
        </strong>
      </div>

      <div className="split-two" style={{ gap: "10px" }}>
        <label style={{ display: "grid", gap: "4px", fontSize: "0.8rem", color: "var(--text-mid)" }}>
          <span>When did the money move?</span>
          <input
            type="date"
            value={txDate}
            onChange={(e) => {
              const val = e.target.value;
              setTxDate(val);
              handleEstimate(val, alertDate);
            }}
            style={{
              padding: "8px 10px",
              borderRadius: "8px",
              border: "1px solid var(--hairline-soft)",
              background: "var(--surface-subcard)",
              color: "var(--text-high)"
            }}
          />
        </label>
        <label style={{ display: "grid", gap: "4px", fontSize: "0.8rem", color: "var(--text-mid)" }}>
          <span>When did the bank alert you?</span>
          <input
            type="date"
            value={alertDate}
            onChange={(e) => {
              const val = e.target.value;
              setAlertDate(val);
              handleEstimate(txDate, val);
            }}
            style={{
              padding: "8px 10px",
              borderRadius: "8px",
              border: "1px solid var(--hairline-soft)",
              background: "var(--surface-subcard)",
              color: "var(--text-high)"
            }}
          />
        </label>
      </div>

      <ul style={{ margin: 0, paddingLeft: "18px", display: "grid", gap: "4px", fontSize: "0.84rem", color: "var(--text-high)" }}>
        {(protection.steps || []).map((step) => (
          <li key={step}>{step}</li>
        ))}
      </ul>

      <p style={{ margin: 0, fontSize: "0.76rem", color: "var(--text-low)", lineHeight: 1.45 }}>
        {protection.disclaimer}
      </p>
    </div>
  );
}
