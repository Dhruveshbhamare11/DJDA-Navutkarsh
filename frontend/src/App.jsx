import { useCallback, useEffect, useState } from "react";
import { motion, AnimatePresence, useScroll } from "framer-motion";
import { checkBackendHealth, fetchFeatureFlags, loadIntentCatalog, routeCustomerMessage } from "./services/triageApi.js";
import { SAMPLE_INTENT_CATALOG, SAMPLE_PERSONA_PROMPTS } from "./data/sampleData.js";
import { AmbientBackdrop } from "./components/AmbientBackdrop.jsx";
import { HeroOverview } from "./components/HeroOverview.jsx";
import { CustomerChatView } from "./components/CustomerChatView.jsx";
import { AgentDeskView } from "./components/AgentDeskView.jsx";
import { ControlRoomView } from "./components/ControlRoomView.jsx";
import { FileUploadView } from "./components/FileUploadView.jsx";
import { DemoTourOverlay } from "./components/DemoTourOverlay.jsx";

const BASE_NAV_VIEWS = [
  { id: "overview", label: "Overview" },
  { id: "customer", label: "Customer Chat" },
  { id: "upload", label: "Batch Upload", flag: "file_upload" },
  { id: "agent", label: "Agent Console" },
  { id: "control", label: "Control Room" }
];

const DEMO_STEPS = [
  {
    id: "overview",
    tab: "overview",
    title: "Harm-Aware Support Triage",
    caption: "IntentFit pairs fine-tuned DistilBERT with 4 safety lanes so theft, fraud, and uncertain queries never get blindly auto-routed."
  },
  {
    id: "red-alert",
    tab: "customer",
    title: "Red Alert & Secret Masking",
    caption: "Arjun reports a stolen phone with a card number and OTP. Sensitive digits are masked as **** and routed immediately to Fraud & Security."
  },
  {
    id: "one-question",
    tab: "customer",
    title: "One Question When Unsure",
    caption: "Ramesh sends a short ambiguous message. Instead of guessing, IntentFit asks one calm clarifying question with two tap buttons."
  },
  {
    id: "agent-console",
    tab: "agent",
    title: "3-Column Agent Console",
    caption: "Support specialists see Red Alerts pinned first, masked transcripts, Top-3 intent probabilities, and one-click label correction."
  },
  {
    id: "control-room",
    tab: "control",
    title: "Rush Hour & Mistake Price Dial",
    caption: "Compare baseline auto-routing vs. our 4-lane Harm Score, tune the Mistake Price threshold, and inspect stress-test metrics."
  }
];

/**
 * Root IntentFit Studio shell with Dark/Normal mode toggle,
 * workspace navigation, and Guided Interactive Demo tour.
 */
export function App() {
  const [activeTab, setActiveTab] = useState("overview");
  const [themeMode, setThemeMode] = useState(() => {
    try {
      return window.localStorage.getItem("intentfit-theme") || "dark";
    } catch {
      return "dark";
    }
  });
  const [autoThreshold, setAutoThreshold] = useState(null);
  const [routedTickets, setRoutedTickets] = useState([]);
  const [intentCatalog, setIntentCatalog] = useState(SAMPLE_INTENT_CATALOG);
  const [backendStatus, setBackendStatus] = useState({ online: false, mode: "offline", safe_mode: false, reason: "" });
  const [featureFlags, setFeatureFlags] = useState({ file_upload: true, voice_input: false, multilingual: false });

  const [demoOpen, setDemoOpen] = useState(false);
  const [demoStep, setDemoStep] = useState(0);
  const [demoAutoPlay, setDemoAutoPlay] = useState(false);
  const [demoDraft, setDemoDraft] = useState("");
  const [demoOutcome, setDemoOutcome] = useState(null);
  const { scrollYProgress } = useScroll();

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", themeMode);
    try {
      window.localStorage.setItem("intentfit-theme", themeMode);
    } catch {
      // Ignore storage errors in restricted environments
    }
  }, [themeMode]);

  useEffect(() => {
    let mounted = true;
    async function bootstrap() {
      try {
        const [health, intents, flags] = await Promise.all([
          checkBackendHealth(),
          loadIntentCatalog(),
          fetchFeatureFlags()
        ]);
        if (!mounted) return;
        setBackendStatus(health);
        if (flags) setFeatureFlags(flags);
        if (Array.isArray(intents) && intents.length > 0) {
          setIntentCatalog(intents);
        }
      } catch (err) {
        console.error("Bootstrap fell back to SAMPLE mode:", err);
      }
    }
    bootstrap();
    return () => {
      mounted = false;
    };
  }, []);

  const handleRecordTicket = useCallback((outcome) => {
    if (!outcome || !outcome.helper_card) return;
    if (typeof outcome.safe_mode === "boolean") {
      setBackendStatus((prev) => ({ ...prev, safe_mode: outcome.safe_mode }));
    }
    if (outcome.smalltalk) {
      return;
    }
    setRoutedTickets((prev) => [outcome, ...prev]);
  }, []);

  const applyDemoStep = useCallback(async (stepIndex) => {
    const step = DEMO_STEPS[stepIndex];
    if (!step) return;
    setActiveTab(step.tab);

    if (step.id === "red-alert") {
      const msg = SAMPLE_PERSONA_PROMPTS[1].message;
      const res = await routeCustomerMessage(msg, autoThreshold);
      setDemoDraft(msg);
      setDemoOutcome(res);
      setRoutedTickets((prev) => [res, ...prev]);
    } else if (step.id === "one-question") {
      const msg = SAMPLE_PERSONA_PROMPTS[2].message;
      const res = await routeCustomerMessage(msg, autoThreshold);
      setDemoDraft(msg);
      setDemoOutcome(res);
      setRoutedTickets((prev) => [res, ...prev]);
    }
  }, [autoThreshold]);

  function handleStartDemo() {
    setDemoOpen(true);
    setDemoStep(0);
    setDemoAutoPlay(false);
    applyDemoStep(0);
  }

  const handleNextDemo = useCallback(() => {
    if (demoStep >= DEMO_STEPS.length - 1) {
      setDemoOpen(false);
      setDemoAutoPlay(false);
      return;
    }
    const next = demoStep + 1;
    setDemoStep(next);
    applyDemoStep(next);
  }, [demoStep, applyDemoStep]);

  function handlePrevDemo() {
    if (demoStep <= 0) return;
    const prev = demoStep - 1;
    setDemoStep(prev);
    applyDemoStep(prev);
  }

  return (
    <>
      <motion.div
        aria-hidden="true"
        style={{
          position: "fixed",
          top: 0,
          left: 0,
          right: 0,
          height: "2px",
          background: "var(--grad-coral)",
          transformOrigin: "0% 50%",
          scaleX: scrollYProgress,
          zIndex: 60
        }}
      />
      <AmbientBackdrop />

      <div className="studio-container">
        <header className="top-nav">
          <button type="button" className="brand-lockup" onClick={() => setActiveTab("overview")}>
            <svg width="24" height="24" viewBox="0 0 24 24" fill="#ea7352" aria-hidden="true">
              <path d="M12 2L14.6 9.4L22 12L14.6 14.6L12 22L9.4 14.6L2 12L9.4 9.4L12 2Z" />
            </svg>
            <span>IntentFit</span>
          </button>

          <nav className="center-pill-nav" aria-label="Primary workspace navigation">
            {BASE_NAV_VIEWS.filter((v) => !v.flag || featureFlags[v.flag]).map((view) => {
              const isActive = activeTab === view.id;
              return (
                <button
                  key={view.id}
                  type="button"
                  onClick={() => setActiveTab(view.id)}
                  className={`center-pill-btn ${isActive ? "is-active" : ""}`}
                >
                  {isActive && (
                    <motion.span
                      layoutId="navPillBg"
                      className="pill-active-bg"
                      transition={{ type: "spring", stiffness: 380, damping: 30 }}
                    />
                  )}
                  {isActive && <span style={{ color: "#ea7352", fontSize: "0.65rem" }} aria-hidden="true">●</span>}
                  <span>{view.label}</span>
                  {view.id === "agent" && routedTickets.length > 0 ? ` (${routedTickets.length})` : ""}
                </button>
              );
            })}
          </nav>

          <div className="nav-right-actions">
            <button
              type="button"
              className="cream-circle-btn"
              title={themeMode === "dark" ? "Switch to Normal (Light) Mode" : "Switch to Dark Mode"}
              aria-label={themeMode === "dark" ? "Switch to Normal Mode" : "Switch to Dark Mode"}
              onClick={() => setThemeMode((prev) => (prev === "dark" ? "light" : "dark"))}
            >
              {themeMode === "dark" ? "☀" : "☾"}
            </button>
            <button type="button" className="dark-pill-btn" onClick={handleStartDemo}>
              <span>Guided Demo</span>
              <span aria-hidden="true">▶</span>
            </button>
          </div>
        </header>

        <main>
          <AnimatePresence mode="wait">
            {activeTab === "overview" && (
              <HeroOverview
                key="overview"
                backendStatus={backendStatus}
                onOpenCustomer={() => setActiveTab("customer")}
                onOpenControl={() => setActiveTab("control")}
              />
            )}
            {activeTab === "customer" && (
              <CustomerChatView
                key={`customer-${demoStep}`}
                autoThreshold={autoThreshold}
                safeMode={backendStatus.safe_mode}
                onRecordTicket={handleRecordTicket}
                onOpenAgent={() => setActiveTab("agent")}
                onOpenUpload={featureFlags.file_upload ? () => setActiveTab("upload") : null}
                voiceEnabled={Boolean(featureFlags.voice_input)}
                multilingualEnabled={Boolean(featureFlags.multilingual)}
                demoDraft={demoOpen ? demoDraft : ""}
                demoOutcome={demoOpen ? demoOutcome : null}
              />
            )}
            {activeTab === "upload" && featureFlags.file_upload && (
              <FileUploadView key="upload" autoThreshold={autoThreshold} />
            )}
            {activeTab === "agent" && (
              <AgentDeskView key="agent" tickets={routedTickets} intentCatalog={intentCatalog} />
            )}
            {activeTab === "control" && (
              <ControlRoomView
                key="control"
                autoThreshold={autoThreshold ?? 0.85}
                onThresholdChange={setAutoThreshold}
                safeMode={backendStatus.safe_mode}
                onNavigateTab={setActiveTab}
                onSafeModeChange={(on, reason) =>
                  setBackendStatus((prev) => ({ ...prev, safe_mode: on, reason: reason || "" }))
                }
              />
            )}
          </AnimatePresence>
        </main>
      </div>

      <DemoTourOverlay
        isOpen={demoOpen}
        steps={DEMO_STEPS}
        currentStep={demoStep}
        isAutoPlaying={demoAutoPlay}
        onPrev={handlePrevDemo}
        onNext={handleNextDemo}
        onToggleAuto={() => setDemoAutoPlay((p) => !p)}
        onClose={() => {
          setDemoOpen(false);
          setDemoAutoPlay(false);
        }}
      />
    </>
  );
}

export default App;
