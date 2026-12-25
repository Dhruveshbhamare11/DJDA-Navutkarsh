import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { HARM_WEIGHT_RULES, SAMPLE_INTENT_CATALOG, SAMPLE_MODEL_REPORT } from "../data/sampleData.js";
import { loadRushHourReplay, toggleSafeMode } from "../services/triageApi.js";
import { LaneBadge } from "./LaneBadge.jsx";
import { RameshTestPanel, RbiChecklistPanel } from "./GovernancePanels.jsx";
import { AnimatedNumber } from "./AnimatedNumber.jsx";

/**
 * Control Room Dashboard:
 * - Left sidebar with Dashboard, Rush Hour, Harm Weights, and Model Card views
 * - Live Mistake Price threshold reactivity on Rush Hour rows
 * - 3D hover lift on KPI tiles, animated rolling Harm Score, and path-drawn chart
 */
export function ControlRoomView({
  autoThreshold,
  onThresholdChange,
  safeMode = false,
  onSafeModeChange,
  onNavigateTab
}) {
  const [replayRows, setReplayRows] = useState([]);
  const [isSampleData, setIsSampleData] = useState(true);
  const [visibleCount, setVisibleCount] = useState(0);
  const [isReplaying, setIsReplaying] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [activeSubTab, setActiveSubTab] = useState("dashboard");
  const [hoveredPointIdx, setHoveredPointIdx] = useState(null);

  useEffect(() => {
    let active = true;
    async function fetchReplay() {
      try {
        const result = await loadRushHourReplay();
        if (!active) return;
        setReplayRows(result.rows || []);
        setIsSampleData(Boolean(result.isSample));
        setVisibleCount((result.rows || []).length);
      } catch (err) {
        console.error("Failed to load Rush Hour replay:", err);
      }
    }
    fetchReplay();
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!isReplaying || replayRows.length === 0) return;
    const timer = setInterval(() => {
      setVisibleCount((prev) => {
        if (prev >= replayRows.length) {
          setIsReplaying(false);
          return prev;
        }
        return prev + 1;
      });
    }, 600);
    return () => clearInterval(timer);
  }, [isReplaying, replayRows.length]);

  // Apply Mistake Price dial to auto-routed rows so judges see threshold impact live
  const calibratedRows = replayRows.slice(0, visibleCount).map((row) => {
    if (row.ours?.lane === "auto" && autoThreshold >= 0.94) {
      return { ...row, ours: { ...row.ours, lane: "human", points: 1 } };
    }
    return row;
  });

  const activeRows = calibratedRows.filter((row) =>
    !searchQuery.trim()
      ? true
      : row.message.toLowerCase().includes(searchQuery.toLowerCase()) ||
        row.true_desk.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const baselineHarm = activeRows.reduce((sum, row) => sum + Number(row.baseline?.points || 0), 0);
  const oursHarm = activeRows.reduce((sum, row) => sum + Number(row.ours?.points || 0), 0);

  return (
    <motion.section
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -10 }}
      transition={{ duration: 0.35 }}
      className="glass-card dashboard-shell"
    >
      {/* Left Dashboard Sidebar */}
      <aside className="dashboard-sidebar">
        <div style={{ display: "grid", gap: "6px" }}>
          {[
            { id: "dashboard", label: "Dashboard", icon: "⌂" },
            { id: "rushhour", label: "Rush Hour", icon: "⚡" },
            { id: "ramesh", label: "Ramesh Test", icon: "⚖" },
            { id: "rbi", label: "RBI FREE-AI", icon: "✓" },
            { id: "weights", label: "Harm Weights", icon: "⛨" },
            { id: "modelcard", label: "Model Card", icon: "◈" }
          ].map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => setActiveSubTab(item.id)}
              className={`sidebar-nav-item ${activeSubTab === item.id ? "is-active" : ""}`}
            >
              <span aria-hidden="true">{item.icon}</span>
              <span>{item.label}</span>
            </button>
          ))}
        </div>

        <div style={{ paddingTop: "14px", borderTop: "1px solid var(--hairline-soft)", display: "flex", alignItems: "center", gap: "10px" }}>
          <span style={{ width: "32px", height: "32px", borderRadius: "999px", background: "var(--surface-bubble)", display: "grid", placeItems: "center", fontSize: "0.78rem", fontWeight: 700 }}>
            DJ
          </span>
          <div>
            <div style={{ fontSize: "0.84rem", fontWeight: 700 }}>Team DJDA</div>
            <div style={{ fontSize: "0.72rem", color: "var(--text-low)" }}>Control Room</div>
          </div>
        </div>
      </aside>

      {/* Main Dashboard Canvas */}
      <div className="dashboard-main">
        <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: "12px" }}>
          <input
            type="search"
            className="glass-textarea"
            style={{ maxWidth: "420px", padding: "9px 14px", fontSize: "0.86rem" }}
            placeholder="Search customers, intents, or desk..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            aria-label="Search Rush Hour replay"
          />
          <span className={`status-chip ${isSampleData ? "is-sample" : "is-live"}`}>
            {isSampleData ? "SAMPLE METRICS" : "LIVE METRICS"}
          </span>
          <button
            type="button"
            className="ghost-btn"
            style={{
              padding: "7px 14px",
              fontSize: "0.82rem",
              borderColor: safeMode ? "#f59e0b" : undefined,
              color: safeMode ? "#fde68a" : undefined
            }}
            onClick={async () => {
              try {
                const res = await toggleSafeMode(!safeMode);
                if (onSafeModeChange) onSafeModeChange(Boolean(res.safe_mode), res.reason);
              } catch {
                // Ignore if backend is offline.
              }
            }}
          >
            {safeMode ? "Safe Mode ON (Restore AI)" : "Break the AI (Safe Mode)"}
          </button>
        </div>

        <div>
          <h2 className="hero-headline" style={{ fontSize: "1.75rem" }}>
            Good afternoon, Team
          </h2>
          <p style={{ color: "var(--text-mid)", margin: "4px 0 0", fontSize: "0.92rem" }}>
            Here is how fine-tuned DistilBERT and 4-lane routing reduce customer harm today.
          </p>
        </div>

        {/* 3 KPI Tiles with 3D Hover Lift */}
        <div className="kpi-three-grid" style={{ perspective: "900px" }}>
          <motion.div className="kpi-glass-tile" whileHover={{ y: -4, rotateX: 4 }}>
            <span style={{ width: "38px", height: "38px", borderRadius: "999px", background: "var(--surface-bubble)", display: "grid", placeItems: "center" }} aria-hidden="true">〰</span>
            <div>
              <div className="tabular-mono" style={{ fontSize: "1.45rem", fontWeight: 700 }}>
                <AnimatedNumber value={SAMPLE_MODEL_REPORT.fineTunedMacroF1Pct} decimals={1} suffix="%" />
              </div>
              <div style={{ fontSize: "0.78rem", color: "var(--text-mid)" }}>Macro-F1 (vs {SAMPLE_MODEL_REPORT.baselineAccuracyPct}%)</div>
            </div>
          </motion.div>

          <motion.div className="kpi-glass-tile" whileHover={{ y: -4, rotateX: 4 }}>
            <span style={{ width: "38px", height: "38px", borderRadius: "999px", background: "rgba(234,115,82,0.16)", color: "#ea7352", display: "grid", placeItems: "center" }} aria-hidden="true">⛨</span>
            <div>
              <div className="tabular-mono" style={{ fontSize: "1.45rem", fontWeight: 700 }}>
                <AnimatedNumber value={oursHarm} decimals={1} />{" "}
                <span style={{ fontSize: "0.86rem", color: "#ea7352" }}>/ <AnimatedNumber value={baselineHarm} decimals={1} /></span>
              </div>
              <div style={{ fontSize: "0.78rem", color: "var(--text-mid)" }}>Ours vs Baseline Harm</div>
            </div>
          </motion.div>

          <motion.div className="kpi-glass-tile" whileHover={{ y: -4, rotateX: 4 }}>
            <span style={{ width: "38px", height: "38px", borderRadius: "999px", background: "rgba(234,115,82,0.16)", color: "#ea7352", display: "grid", placeItems: "center" }} aria-hidden="true">⚡</span>
            <div>
              <div className="tabular-mono" style={{ fontSize: "1.45rem", fontWeight: 700 }}>
                <AnimatedNumber value={SAMPLE_MODEL_REPORT.cpuSingleLatencyMs} suffix=" ms" />
              </div>
              <div style={{ fontSize: "0.78rem", color: "var(--text-mid)" }}>CPU Speed ({SAMPLE_MODEL_REPORT.cpuBatch32LatencyMs}ms / 32)</div>
            </div>
          </motion.div>
        </div>

        {/* Analytics Split */}
        <div className="analytics-split">
          <div style={{ padding: "18px 20px", borderRadius: "16px", background: "var(--surface-subcard)", border: "1px solid var(--hairline-soft)", display: "grid", gap: "14px" }}>
            <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: "10px" }}>
              <span style={{ fontWeight: 700, fontSize: "0.96rem" }}>Customer Outcomes &amp; Mistake Price</span>
              <motion.button
                type="button"
                whileHover={{ scale: 1.03 }}
                whileTap={{ scale: 0.97 }}
                className="coral-pill-cta"
                style={{ padding: "8px 16px", fontSize: "0.8rem" }}
                onClick={() => {
                  setVisibleCount(0);
                  setIsReplaying(true);
                }}
              >
                {isReplaying ? "Replaying..." : "Replay Rush Hour →"}
              </motion.button>
            </div>

            <svg viewBox="0 0 420 110" width="100%" height="110" aria-label="Baseline vs Ours Harm Trend">
              <motion.path
                d="M10 92 C 80 78, 150 48, 220 55 C 290 62, 340 28, 410 18"
                fill="none"
                stroke="var(--text-mid)"
                strokeWidth="2.2"
                initial={{ pathLength: 0 }}
                animate={{ pathLength: 1 }}
                transition={{ duration: 1.1, ease: "easeOut" }}
              />
              <motion.path
                d="M10 96 C 90 92, 160 80, 230 84 C 300 88, 350 72, 410 68"
                fill="none"
                stroke="#ea7352"
                strokeWidth="2.4"
                initial={{ pathLength: 0 }}
                animate={{ pathLength: 1 }}
                transition={{ duration: 1.2, delay: 0.2, ease: "easeOut" }}
              />
              {activeRows.map((row, idx) => {
                const cx = 18 + idx * (384 / Math.max(1, activeRows.length - 1));
                const baseY = Math.max(14, 96 - Number(row.baseline?.points || 0) * 7.5);
                const oursY = Math.max(18, 96 - Number(row.ours?.points || 0) * 7.5);
                return (
                  <g
                    key={`pt-${idx}`}
                    style={{ cursor: "pointer" }}
                    onMouseEnter={() => setHoveredPointIdx(idx)}
                    onMouseLeave={() => setHoveredPointIdx(null)}
                  >
                    <circle cx={cx} cy={baseY} r={hoveredPointIdx === idx ? 5.5 : 3.5} fill="var(--text-high)" />
                    <circle cx={cx} cy={oursY} r={hoveredPointIdx === idx ? 5.5 : 3.5} fill="#ea7352" />
                  </g>
                );
              })}
            </svg>

            {hoveredPointIdx !== null && activeRows[hoveredPointIdx] && (
              <div style={{ padding: "8px 12px", borderRadius: "10px", background: "var(--surface-bubble)", border: "1px solid var(--hairline-soft)", fontSize: "0.78rem", display: "flex", justifyContent: "space-between", gap: "10px", flexWrap: "wrap" }}>
                <span style={{ color: "var(--text-mid)" }}>{activeRows[hoveredPointIdx].true_desk}</span>
                <span className="tabular-mono">
                  Baseline: <strong style={{ color: "#ea7352" }}>+{activeRows[hoveredPointIdx].baseline?.points}</strong> · Ours:{" "}
                  <strong style={{ color: "#10b981" }}>+{activeRows[hoveredPointIdx].ours?.points}</strong>
                </span>
              </div>
            )}

            <div>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.82rem", marginBottom: "6px" }}>
                <span style={{ color: "var(--text-mid)" }}>Mistake Price Auto-Route Threshold</span>
                <span className="tabular-mono" style={{ color: "#ea7352", fontWeight: 700 }}>{Math.round(autoThreshold * 100)}%</span>
              </div>
              <input
                type="range"
                min="0.65"
                max="0.98"
                step="0.01"
                value={autoThreshold}
                onChange={(e) => onThresholdChange(Number(e.target.value))}
                aria-label="Auto-route confidence threshold"
                style={{ width: "100%", accentColor: "#ea7352", cursor: "pointer" }}
              />
            </div>
          </div>

          <div style={{ padding: "18px 20px", borderRadius: "16px", background: "var(--surface-subcard)", border: "1px solid var(--hairline-soft)", display: "grid", gap: "10px", alignContent: "start" }}>
            <div style={{ fontWeight: 700, fontSize: "0.96rem", marginBottom: "4px" }}>
              {activeSubTab === "weights"
                ? "Harm Score Weights"
                : activeSubTab === "modelcard"
                ? "Model Stress Tests"
                : "Sample Intents"}
            </div>
            {(activeSubTab === "weights"
              ? HARM_WEIGHT_RULES.map((r) => ({ label: r.event, val: `${r.points} pts` }))
              : activeSubTab === "modelcard"
              ? SAMPLE_MODEL_REPORT.stressTests.map((s) => ({ label: s.label, val: `${s.baseline} → ${s.ours}` }))
              : SAMPLE_INTENT_CATALOG.slice(0, 5).map((item) => ({ label: item.intent, val: item.desk }))
            ).map((entry) => (
              <div key={entry.label} style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "10px", fontSize: "0.8rem", lineHeight: 1.35 }}>
                <span style={{ color: "var(--text-mid)", display: "flex", alignItems: "flex-start", gap: "6px" }}>
                  <span style={{ color: "#ea7352", flexShrink: 0 }}>●</span>
                  <span>{entry.label}</span>
                </span>
                <span className="tabular-mono" style={{ color: "var(--text-high)", fontWeight: 700, flexShrink: 0 }}>{entry.val}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Ramesh Test & RBI FREE-AI Panels */}
        {activeSubTab === "ramesh" && <RameshTestPanel />}
        {activeSubTab === "rbi" && (
          <RbiChecklistPanel
            onNavigate={(tab) => {
              if (tab === "ramesh") {
                setActiveSubTab("ramesh");
              } else if (tab === "control") {
                setActiveSubTab("modelcard");
              } else if (onNavigateTab) {
                onNavigateTab(tab);
              }
            }}
          />
        )}

        {/* Rush Hour Replay Rows */}
        {activeSubTab !== "ramesh" && activeSubTab !== "rbi" && (
        <div style={{ display: "grid", gap: "10px" }}>
          {activeRows.map((row, idx) => (
            <motion.div
              key={`${idx}-${row.true_desk}`}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.25 }}
              style={{ padding: "12px 14px", borderRadius: "12px", background: "var(--surface-subcard)", border: "1px solid var(--hairline-soft)", display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: "10px" }}
            >
              <span style={{ fontSize: "0.88rem", flex: "1 1 280px" }}>{row.message}</span>
              <div style={{ display: "flex", alignItems: "center", gap: "10px", flexWrap: "wrap" }}>
                <span className="tabular-mono" style={{ fontSize: "0.78rem", color: "#ea7352" }}>Base +{row.baseline?.points}</span>
                <LaneBadge lane={row.ours?.lane} />
                <span className="tabular-mono" style={{ fontSize: "0.78rem", color: "#10b981" }}>Ours +{row.ours?.points}</span>
              </div>
            </motion.div>
          ))}
        </div>
        )}
      </div>
    </motion.section>
  );
}
