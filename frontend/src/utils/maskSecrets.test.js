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

  it("caps message length at 500 characters", () => {
    const longInput = "a".repeat(650);
    expect(maskSensitiveTokens(longInput).length).toBe(500);
  });
});

describe("routeCustomerMessage (SAMPLE fallback)", () => {
  it("routes theft/fraud messages to the red lane with masked secrets", async () => {
    const result = await routeCustomerMessage("My phone was stolen and pin 1234 was used", 0.9);
    expect(result.lane).toBe("red");
    expect(result.desk).toBe("Fraud and security");
    expect(result.helper_card.message).not.toContain("1234");
  });
});
