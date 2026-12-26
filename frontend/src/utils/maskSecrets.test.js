import { describe, expect, it } from "vitest";
import { maskSensitiveTokens } from "./maskSecrets.js";
import { routeCustomerMessage } from "../services/triageApi.js";

describe("maskSensitiveTokens", () => {
  it("masks 16-digit card numbers and OTP values", () => {
    const raw = "Someone used my card 4532 8810 2291 0044 with OTP 849201";
    const masked = maskSensitiveTokens(raw);
    expect(masked).not.toContain("4532");
    expect(masked).not.toContain("849201");
    expect(masked).toContain("****");
  });

  it("masks prefix OTP, password, account and Aadhaar while preserving amounts and years", () => {
    const raw = "4321 is my otp and my password is Secret123, aadhaar 1234 5678 9012, paid 5000 in 2026";
    const masked = maskSensitiveTokens(raw);
    expect(masked).not.toContain("4321");
    expect(masked).not.toContain("Secret123");
    expect(masked).not.toContain("9012");
    expect(masked).toContain("5000");
    expect(masked).toContain("2026");
  });

  it("caps message length at 500 characters", () => {
    const longInput = "a".repeat(650);
    expect(maskSensitiveTokens(longInput).length).toBe(500);
  });
});

describe("routeCustomerMessage (offline safety & explicit SAMPLE mock)", () => {
  it("refuses to invent a fake route when backend is offline without mock flag", async () => {
    window.localStorage.removeItem("intentfit-mock");
    await expect(
      routeCustomerMessage("My phone was stolen and pin 1234 was used", 0.9)
    ).rejects.toThrow("Message was NOT sent");
  });

  it("routes theft/fraud messages to red lane only when explicit mock is enabled", async () => {
    window.localStorage.setItem("intentfit-mock", "1");
    try {
      const result = await routeCustomerMessage("My phone was stolen and pin 1234 was used", 0.9);
      expect(result.isSample).toBe(true);
      expect(result.lane).toBe("red");
      expect(result.desk).toBe("Fraud and security");
      expect(result.helper_card.message).not.toContain("1234");
    } finally {
      window.localStorage.removeItem("intentfit-mock");
    }
  });
});
