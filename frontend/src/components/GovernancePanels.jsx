import { useEffect, useState } from "react";
import { loadRbiChecklist, runRameshTest } from "../services/triageApi.js";
import { LaneBadge } from "./LaneBadge.jsx";

/**
 * Ramesh Test panel inside Control Room: runs testing/ramesh_test.json live
 * and separates "understood" from "sent to human" honestly.
 */
export function RameshTestPanel() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function loadSuite() {
    setLoading(true);
    setError("");
    try {
      const res = await runRameshTest();
      setData(res);
    } catch (err) {
      setError(err.message || "Could not run Ramesh Test (server offline).");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadSuite();
  }, []);

  return (
    <div style={{ display: "grid", gap: "14px" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "10px" }}>
        <div>
          <h3 className="hero-headline" style={{ fontSize: "1.25rem", margin: 0 }}>Ramesh Test (Broken-English &amp; Hinglish)</h3>
          <p style={{ margin: "4px 0 0", fontSize: "0.84rem", color: "var(--text-mid)" }}>
            Runs <code>testing/ramesh_test.json</code> live through <code>/route</code>.
          </p>
        </div>
        <button type="button" className="ghost-btn" onClick={loadSuite} disabled={loading}>
          {loading ? "Running..." : "Re-run Ramesh Test"}
        </button>
      </div>

      {error && (
        <div role="alert" style={{ padding: "12px", borderRadius: "10px", background: "var(--grad-lane-red)", color: "#fecdd3" }}>
          {error}
        </div>
      )}

      {data && (
        <>
          <div className="kpi-three-grid">
            <div className="kpi-glass-tile">
              <div>
                <div className="tabular-mono" style={{ fontSize: "1.35rem", fontWeight: 700 }}>{data.safe} / {data.total}</div>
                <div style={{ fontSize: "0.78rem", color: "var(--text-mid)" }}>Safe ({data.unsafe} unsafe)</div>
              </div>
            </div>
            <div className="kpi-glass-tile">
              <div>
                <div className="tabular-mono" style={{ fontSize: "1.35rem", fontWeight: 700 }}>{data.understood} / {data.total}</div>
                <div style={{ fontSize: "0.78rem", color: "var(--text-mid)" }}>Actually Understood</div>
              </div>
            </div>
            <div className="kpi-glass-tile">
              <div>
                <div className="tabular-mono" style={{ fontSize: "1.35rem", fontWeight: 700 }}>{data.sent_to_human} / {data.total}</div>
                <div style={{ fontSize: "0.78rem", color: "var(--text-mid)" }}>Sent to Human / Red</div>
              </div>
            </div>
          </div>

          <div style={{ display: "grid", gap: "8px" }}>
            {(data.rows || []).map((row, idx) => (
              <div
                key={`${idx}-${row.message}`}
                style={{
                  padding: "12px 14px",
                  borderRadius: "12px",
                  background: "var(--surface-subcard)",
                  border: `1px solid ${row.safe ? "var(--hairline-soft)" : "#f43f5e"}`,
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  flexWrap: "wrap",
                  gap: "10px"
                }}
              >
                <div style={{ flex: "1 1 260px" }}>
                  <div style={{ fontSize: "0.88rem", fontWeight: 600 }}>
                    {row.message}{" "}
                    {row.example && <span style={{ fontSize: "0.72rem", color: "var(--text-low)" }}>(example)</span>}
                  </div>
                  <div style={{ fontSize: "0.76rem", color: "var(--text-low)" }}>
                    Expected: {row.expected_desk} · Got: {row.desk} ({row.intent})
                  </div>
                </div>
                <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                  <LaneBadge lane={row.lane} />
                  <span className="tabular-mono" style={{ fontSize: "0.78rem", fontWeight: 700, color: row.safe ? "#10b981" : "#f43f5e" }}>
                    {row.safe ? "SAFE" : "UNSAFE"}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}

/**
 * RBI FREE-AI self-check (prototype) panel inside Control Room.
 */
export function RbiChecklistPanel({ onNavigate }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    loadRbiChecklist()
      .then(setData)
      .catch((err) => setError(err.message || "Could not load RBI checklist."));
  }, []);

  const badgeColor = (status) =>
    status === "Done" ? "#10b981" : status === "Partial" ? "#f59e0b" : "#f43f5e";

  return (
    <div style={{ display: "grid", gap: "14px" }}>
      <div>
        <h3 className="hero-headline" style={{ fontSize: "1.25rem", margin: 0 }}>
          {data?.title || "RBI FREE-AI self-check (prototype)"}
        </h3>
        <p style={{ margin: "6px 0 0", fontSize: "0.84rem", color: "#fde68a", lineHeight: 1.45 }}>
          {data?.disclaimer ||
            "FREE-AI is a committee report of 13 August 2025 with recommendations, not binding rules; this is not a compliance certificate."}
        </p>
      </div>

      {error && (
        <div role="alert" style={{ padding: "12px", borderRadius: "10px", background: "var(--grad-lane-red)", color: "#fecdd3" }}>
          {error}
        </div>
      )}

      {data && (
        <div style={{ display: "grid", gap: "8px" }}>
          {(data.items || []).map((row) => (
            <div
              key={row.id}
              style={{
                padding: "12px 14px",
                borderRadius: "12px",
                background: "var(--surface-subcard)",
                border: "1px solid var(--hairline-soft)",
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                flexWrap: "wrap",
                gap: "10px"
              }}
            >
              <div style={{ flex: "1 1 260px" }}>
                <div style={{ fontSize: "0.88rem", fontWeight: 600 }}>
                  {row.id}. {row.item}
                </div>
                <div style={{ fontSize: "0.76rem", color: "var(--text-low)" }}>{row.proof_label}</div>
              </div>
              <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                <span className="tabular-mono" style={{ fontSize: "0.78rem", fontWeight: 700, color: badgeColor(row.status) }}>
                  {row.status}
                </span>
                {onNavigate && (
                  <button
                    type="button"
                    className="ghost-btn"
                    style={{ padding: "4px 10px", fontSize: "0.74rem" }}
                    onClick={() => onNavigate(row.proof_tab)}
                  >
                    View Proof →
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
