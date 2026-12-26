import { useState } from "react";
import { motion } from "framer-motion";
import { uploadMessagesFile } from "../services/triageApi.js";
import { maskSensitiveTokens } from "../utils/maskSecrets.js";
import { LaneBadge } from "./LaneBadge.jsx";

const MAX_BYTES = 1024 * 1024;
const MAX_MESSAGES = 200;

/**
 * Neutralize spreadsheet formula injection (leading =, +, -, @) and quote for CSV.
 */
export function sanitizeCsvCell(value) {
  let str = String(value ?? "");
  if (/^[=+\-@]/.test(str)) {
    str = `'${str}`;
  }
  if (/[",\r\n]/.test(str)) {
    return `"${str.replace(/"/g, '""')}"`;
  }
  return str;
}

// Quote-aware CSV row parser so commas inside quoted messages stay intact.
function splitCsvRow(line) {
  const cols = [];
  let cur = "";
  let inQuotes = false;
  for (let i = 0; i < line.length; i += 1) {
    const ch = line[i];
    if (ch === '"') {
      if (inQuotes && line[i + 1] === '"') {
        cur += '"';
        i += 1;
      } else {
        inQuotes = !inQuotes;
      }
    } else if (ch === "," && !inQuotes) {
      cols.push(cur.trim());
      cur = "";
    } else {
      cur += ch;
    }
  }
  cols.push(cur.trim());
  return cols;
}

// Validate CSV header for required 'message' column and extract preview rows.
function parseCsvPreviewLines(text) {
  const lines = text.split(/\r?\n/).filter((l) => l.trim().length > 0);
  if (lines.length === 0) return { error: "CSV file is empty.", preview: [] };
  const headers = splitCsvRow(lines[0]).map((h) => h.toLowerCase());
  const msgIdx = headers.indexOf("message");
  if (msgIdx === -1) {
    return { error: "CSV must have a 'message' column.", preview: [] };
  }
  const preview = [];
  for (let i = 1; i < lines.length; i += 1) {
    const cols = splitCsvRow(lines[i]);
    const val = (cols[msgIdx] || "").trim();
    if (val) preview.push(val);
  }
  return { error: "", preview };
}

/**
 * Batch file upload screen (.txt, .csv, text .pdf).
 * Validates limits client-side, previews masked lines, and exports formula-safe CSV.
 */
export function FileUploadView({ autoThreshold = null }) {
  const [selectedFile, setSelectedFile] = useState(null);
  const [previewRows, setPreviewRows] = useState([]);
  const [previewNote, setPreviewNote] = useState("");
  const [errorMsg, setErrorMsg] = useState("");
  const [isUploading, setIsUploading] = useState(false);
  const [result, setResult] = useState(null);

  // Validate size/extension and build a masked preview before sending to /upload.
  async function handleFileSelect(event) {
    const file = event.target.files?.[0] || null;
    setResult(null);
    setErrorMsg("");
    setPreviewRows([]);
    setPreviewNote("");
    setSelectedFile(null);

    if (!file) return;
    if (file.size > MAX_BYTES) {
      setErrorMsg("File exceeds 1 MB limit.");
      return;
    }

    const lowerName = file.name.toLowerCase();
    if (/\.(png|jpe?g|webp|gif|bmp|tiff?|svg)$/.test(lowerName)) {
      setErrorMsg("Images are not supported. Please upload a .txt, .csv (message column), or text PDF.");
      return;
    }
    if (!/\.(txt|csv|pdf)$/.test(lowerName)) {
      setErrorMsg("Unsupported file type. Allowed: .txt, .csv, and text .pdf.");
      return;
    }

    setSelectedFile(file);
    if (lowerName.endsWith(".pdf")) {
      setPreviewNote("Text PDF selected. Scanned/image-only PDFs will be rejected on upload.");
      return;
    }

    const text = await file.text();
    if (lowerName.endsWith(".txt")) {
      const lines = text.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
      if (lines.length > MAX_MESSAGES) {
        setErrorMsg(`File has ${lines.length} messages (max ${MAX_MESSAGES}).`);
        return;
      }
      setPreviewRows(lines.map((l) => maskSensitiveTokens(l)));
      return;
    }

    const parsed = parseCsvPreviewLines(text);
    if (parsed.error) {
      setErrorMsg(parsed.error);
      return;
    }
    if (parsed.preview.length > MAX_MESSAGES) {
      setErrorMsg(`CSV has ${parsed.preview.length} messages (max ${MAX_MESSAGES}).`);
      return;
    }
    setPreviewRows(parsed.preview.map((l) => maskSensitiveTokens(l)));
  }

  // Submit selected file to POST /upload for in-memory batch routing.
  async function handleRunBatch() {
    if (!selectedFile || isUploading) return;
    setIsUploading(true);
    setErrorMsg("");
    try {
      const data = await uploadMessagesFile(selectedFile, autoThreshold);
      setResult(data);
    } catch (err) {
      setErrorMsg(err.message || "Batch upload failed.");
    } finally {
      setIsUploading(false);
    }
  }

  // Export routed results to CSV with formula-injection neutralization.
  function handleDownloadCsv() {
    if (!result?.rows?.length) return;
    const header = ["message", "intent", "desk", "lane", "reason"].join(",");
    const body = result.rows.map((row) =>
      [
        sanitizeCsvCell(row.message),
        sanitizeCsvCell(row.intent),
        sanitizeCsvCell(row.desk),
        sanitizeCsvCell(row.lane),
        sanitizeCsvCell(row.reason)
      ].join(",")
    );
    const csvContent = [header, ...body].join("\r\n");
    const blob = new window.Blob([csvContent], { type: "text/csv;charset=utf-8;" });
    const url = window.URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "intentfit_upload_results.csv";
    link.click();
    window.URL.revokeObjectURL(url);
  }

  return (
    <motion.section
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -12 }}
      transition={{ duration: 0.28 }}
      style={{ display: "grid", gap: "20px" }}
    >
      <div className="glass-card panel-pad">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", flexWrap: "wrap", gap: "12px" }}>
          <div>
            <span className="eyebrow">Batch Triage · Privacy-First</span>
            <h2 className="hero-headline" style={{ fontSize: "clamp(1.6rem, 3vw, 2.2rem)", marginTop: "6px" }}>
              Upload Support Messages
            </h2>
            <p style={{ color: "var(--text-mid)", margin: "6px 0 0", fontSize: "0.94rem" }}>
              Accepts <code>.txt</code>, <code>.csv</code> (column <code>message</code>), and text-based <code>.pdf</code> (max 1 MB, 200 messages). Files are processed in memory and never saved. Uploads do not count toward repeat contacts.
            </p>
          </div>
          {result && (
            <button type="button" className="ghost-btn" onClick={handleDownloadCsv}>
              Download Results CSV ↓
            </button>
          )}
        </div>

        <div style={{ display: "flex", flexWrap: "wrap", gap: "12px", alignItems: "center", marginTop: "18px" }}>
          <input
            type="file"
            accept=".txt,.csv,.pdf"
            aria-label="Upload support messages file"
            onChange={handleFileSelect}
            style={{ color: "var(--text-mid)" }}
          />
          <button
            type="button"
            className="coral-pill-cta"
            disabled={!selectedFile || Boolean(errorMsg) || isUploading}
            onClick={handleRunBatch}
          >
            <span>{isUploading ? "Routing Batch..." : "Route Uploaded Messages"}</span>
            <span aria-hidden="true">→</span>
          </button>
        </div>

        {errorMsg && (
          <div role="alert" style={{ marginTop: "14px", padding: "12px 14px", borderRadius: "12px", background: "var(--grad-lane-red)", color: "#fecdd3" }}>
            {errorMsg}
          </div>
        )}

        {previewNote && !result && (
          <p style={{ marginTop: "12px", color: "var(--text-mid)", fontSize: "0.88rem" }}>{previewNote}</p>
        )}

        {previewRows.length > 0 && !result && (
          <div style={{ marginTop: "16px" }}>
            <div style={{ fontSize: "0.84rem", color: "var(--text-mid)", marginBottom: "8px" }}>
              Preview ({previewRows.length} messages, secrets masked):
            </div>
            <div style={{ maxHeight: "200px", overflowY: "auto", display: "grid", gap: "6px", padding: "10px", borderRadius: "12px", border: "1px solid var(--border-subtle)" }}>
              {previewRows.slice(0, 15).map((line, i) => (
                <div key={i} className="tabular-mono" style={{ fontSize: "0.82rem", color: "var(--text-high)" }}>
                  {i + 1}. {line.length > 500 ? `${line.slice(0, 500)}… [will be cut]` : line}
                </div>
              ))}
              {previewRows.length > 15 && (
                <div style={{ fontSize: "0.8rem", color: "var(--text-low)" }}>
                  …and {previewRows.length - 15} more messages
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      {result && (
        <div className="glass-card panel-pad" style={{ display: "grid", gap: "16px" }}>
          <div style={{ display: "flex", flexWrap: "wrap", gap: "12px", justifyContent: "space-between", alignItems: "center" }}>
            <div style={{ display: "flex", flexWrap: "wrap", gap: "10px", alignItems: "center" }}>
              <span className="tabular-mono" style={{ fontSize: "0.86rem" }}>Total: {result.total}</span>
              <span className="tabular-mono" style={{ fontSize: "0.86rem", color: "#fb7185" }}>Red: {result.lane_counts?.red ?? 0}</span>
              <span className="tabular-mono" style={{ fontSize: "0.86rem", color: "#fbbf24" }}>Human: {result.lane_counts?.human ?? 0}</span>
              <span className="tabular-mono" style={{ fontSize: "0.86rem", color: "#60a5fa" }}>Question: {result.lane_counts?.question ?? 0}</span>
              <span className="tabular-mono" style={{ fontSize: "0.86rem", color: "#34d399" }}>Auto: {result.lane_counts?.auto ?? 0}</span>
            </div>
            <span className="tabular-mono" style={{ fontSize: "0.84rem", color: "var(--text-mid)" }}>
              Time taken: {result.elapsed_ms} ms
            </span>
          </div>

          {result.cut_count > 0 && (
            <div style={{ padding: "10px 12px", borderRadius: "10px", border: "1px solid rgba(251, 191, 36, 0.35)", fontSize: "0.85rem", color: "var(--text-mid)" }}>
              {result.cut_count} message(s) exceeded 500 characters and were truncated (row #{result.cut_rows.join(", #")}).
            </div>
          )}

          <div style={{ overflowX: "auto" }}>
            <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "0.86rem" }}>
              <thead>
                <tr style={{ textAlign: "left", borderBottom: "1px solid var(--border-subtle)", color: "var(--text-low)" }}>
                  <th style={{ padding: "8px 10px" }}>Message</th>
                  <th style={{ padding: "8px 10px" }}>Intent</th>
                  <th style={{ padding: "8px 10px" }}>Desk</th>
                  <th style={{ padding: "8px 10px" }}>Lane</th>
                  <th style={{ padding: "8px 10px" }}>Reason</th>
                </tr>
              </thead>
              <tbody>
                {result.rows.map((row) => (
                  <tr key={row.row_number} style={{ borderBottom: "1px solid var(--border-subtle)" }}>
                    <td style={{ padding: "10px" }}>
                      {row.message}
                      {row.was_cut && (
                        <span style={{ marginLeft: "6px", fontSize: "0.75rem", color: "#fbbf24" }}>(cut at 500)</span>
                      )}
                    </td>
                    <td className="tabular-mono" style={{ padding: "10px", fontSize: "0.8rem" }}>{row.intent}</td>
                    <td style={{ padding: "10px" }}>{row.desk}</td>
                    <td style={{ padding: "10px" }}><LaneBadge lane={row.lane} /></td>
                    <td style={{ padding: "10px", color: "var(--text-mid)" }}>{row.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </motion.section>
  );
}
