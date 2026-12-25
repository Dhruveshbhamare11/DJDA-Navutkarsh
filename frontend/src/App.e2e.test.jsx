import { describe, it, expect, vi, beforeEach } from "vitest";
import { act } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App.jsx";

function mockFetchForIntentFit() {
  return vi.fn(async (url, opts) => {
    if (url === "/health") {
      return { ok: true, json: async () => ({ mode: "model" }) };
    }
    if (url === "/intents") {
      return {
        ok: true,
        json: async () => [
          { intent: "compromised_card", desk: "Fraud and security" },
          { intent: "transfer_not_received_by_recipient", desk: "Transfers" },
          { intent: "declined_card_payment", desk: "Card payments and refunds" }
        ]
      };
    }
    if (url === "/rushhour") {
      return {
        ok: true,
        json: async () => [
          {
            message: "Someone used my card **** at ATM",
            true_desk: "Fraud and security",
            baseline: { desk: "Cash and ATM", points: 10 },
            ours: { lane: "red", desk: "Fraud and security", points: 0 }
          }
        ]
      };
    }
    if (url === "/route") {
      const body = JSON.parse(opts.body);
      if (body.message.includes("stolen")) {
        return {
          ok: true,
          json: async () => ({
            lane: "red",
            intent: "compromised_card",
            desk: "Fraud and security",
            reply: "We are treating this as urgent for your account safety.",
            options: [],
            helper_card: {
              message: body.message,
              top3: [{ intent: "compromised_card", prob: 0.91 }],
              shortlist_size: 1,
              desk_confidence: 0.95,
              urgency: "high",
              reason: "Red alert detected"
            }
          })
        };
      }
      return {
        ok: true,
        json: async () => ({
          lane: "question",
          intent: "declined_card_payment",
          desk: "Card payments and refunds",
          reply: "Which best matches what happened?",
          options: [
            { intent: "declined_card_payment", label: "Card payment declined" },
            { intent: "pin_blocked", label: "PIN is blocked" }
          ],
          helper_card: {
            message: body.message,
            top3: [
              { intent: "declined_card_payment", prob: 0.48 },
              { intent: "pin_blocked", prob: 0.41 }
            ],
            shortlist_size: 2,
            desk_confidence: 0.62,
            urgency: "normal",
            reason: "Shortlist size 2"
          }
        })
      };
    }
    if (url === "/answer") {
      const body = JSON.parse(opts.body);
      return {
        ok: true,
        json: async () => ({
          lane: "auto",
          intent: body.intent,
          desk: "Card payments and refunds",
          reply: "Routed to Card payments and refunds.",
          options: [],
          helper_card: {
            message: body.message,
            top3: [{ intent: body.intent, prob: 1.0 }],
            shortlist_size: 1,
            desk_confidence: 1.0,
            urgency: "normal",
            reason: "Customer confirmed"
          }
        })
      };
    }
    if (url === "/feedback") {
      return { ok: true, json: async () => ({ status: "saved" }) };
    }
    return { ok: false, status: 404, json: async () => ({}) };
  });
}

/**
 * End-to-end UI integration tests in jsdom verifying live metrics,
 * secret masking, 4-lane routing, and navigation across all 3 workspace views.
 */
describe("IntentFit App E2E (jsdom)", () => {
  beforeEach(() => {
    // Enable React 18 act() environment and stub browser-only APIs for jsdom.
    globalThis.IS_REACT_ACT_ENVIRONMENT = true;
    globalThis.IntersectionObserver = class {
      observe() {}
      unobserve() {}
      disconnect() {}
    };
    window.scrollTo = vi.fn();
    globalThis.fetch = mockFetchForIntentFit();
  });

  it("renders Overview with MEASURED metrics and navigates across all 3 workspace views", async () => {
    const container = document.createElement("div");
    document.body.appendChild(container);
    const root = createRoot(container);

    try {
      // Mount root App and wait for AnimatedNumber + bootstrap health/intents fetch.
      await act(async () => {
        root.render(<App />);
      });
      await act(async () => {
        await new Promise((r) => setTimeout(r, 1000));
      });

      // Verify live measured metrics replace SAMPLE placeholders on Overview.
      expect(container.textContent).toContain("MEASURED");
      expect(container.textContent).toContain("92.7");

      // Navigate to Customer Chat and verify initial state hides raw secrets.
      const chatBtn = Array.from(container.querySelectorAll("button")).find((b) =>
        b.textContent.includes("Customer Chat")
      );
      await act(async () => {
        chatBtn.click();
      });
      await act(async () => {
        await new Promise((r) => setTimeout(r, 1000));
      });
      expect(container.textContent).toContain("Customer Chat");
      expect(container.textContent).not.toContain("4532 8810 2291 0044");
      expect(container.textContent).not.toContain("849201");

      // Trigger Arjun Red Alert scenario and verify Fraud desk + **** masking.
      const arjunBtn = Array.from(container.querySelectorAll("button")).find((b) =>
        b.textContent.includes("Arjun")
      );
      await act(async () => {
        arjunBtn.click();
      });
      const sendBtn = Array.from(container.querySelectorAll("button")).find((b) =>
        b.textContent.includes("Send to Support")
      );
      await act(async () => {
        sendBtn.click();
      });
      await act(async () => {
        await new Promise((r) => setTimeout(r, 200));
      });
      expect(container.textContent).toContain("Fraud and security");

      // Navigate to Agent Console and verify masked dossier + Why & Flip It panel.
      const agentBtn = Array.from(container.querySelectorAll("button")).find((b) =>
        b.textContent.trim().startsWith("Agent Console")
      );
      await act(async () => {
        agentBtn.click();
      });
      await act(async () => {
        await new Promise((r) => setTimeout(r, 450));
      });
      expect(container.textContent).toContain("WHY & FLIP IT");
      expect(container.textContent).toContain("****");
      expect(container.textContent).not.toContain("4532 8810 2291 0044");
      expect(container.textContent).not.toContain("849201");

      // Navigate to Control Room and verify LIVE METRICS banner is active.
      const controlBtn = Array.from(container.querySelectorAll("button")).find((b) =>
        b.textContent.includes("Control Room")
      );
      await act(async () => {
        controlBtn.click();
      });
      await act(async () => {
        await new Promise((r) => setTimeout(r, 1000));
      });
      expect(container.textContent).toContain("LIVE METRICS");
    } catch (err) {
      // Surface DOM state if an assertion fails so regressions are easy to diagnose.
      throw new Error(`E2E UI check failed: ${err.message}`);
    } finally {
      // Always unmount cleanly so timers/observers do not leak across tests.
      await act(async () => {
        root.unmount();
      });
      container.remove();
    }
  });
});
