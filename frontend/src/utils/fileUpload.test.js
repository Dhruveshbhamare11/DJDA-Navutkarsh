import { describe, expect, it } from "vitest";
import { sanitizeCsvCell } from "../components/FileUploadView.jsx";

describe("sanitizeCsvCell", () => {
  it("prefixes formula-injection characters with a single quote", () => {
    expect(sanitizeCsvCell("=CMD()")).toBe("'=CMD()");
    expect(sanitizeCsvCell("+1+1")).toBe("'+1+1");
    expect(sanitizeCsvCell("-100")).toBe("'-100");
    expect(sanitizeCsvCell("@SUM(A1)")).toBe("'@SUM(A1)");
  });

  it("quotes cells containing commas or quotes", () => {
    expect(sanitizeCsvCell('hello, "world"')).toBe('"hello, ""world"""');
  });
});
