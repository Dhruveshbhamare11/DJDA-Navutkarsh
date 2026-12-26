import { useEffect, useRef, useState } from "react";
import { transcribeAudio } from "../services/triageApi.js";

const MAX_RECORD_SECONDS = 30;

/**
 * Browser MediaRecorder control + EN/HI/MR language selector for Customer Chat.
 * Populates the draft box so the customer always reviews before sending.
 */
export function VoiceMicControl({
  language = "en",
  onLanguageChange,
  onTranscript,
  onError,
  showMic = true,
  disabled = false
}) {
  const [isRecording, setIsRecording] = useState(false);
  const [isTranscribing, setIsTranscribing] = useState(false);
  const [secondsLeft, setSecondsLeft] = useState(MAX_RECORD_SECONDS);

  const recorderRef = useRef(null);
  const streamRef = useRef(null);
  const chunksRef = useRef([]);
  const timerRef = useRef(null);

  // Clean up timer and active microphone tracks when component unmounts.
  useEffect(() => {
    return () => {
      if (timerRef.current) window.clearInterval(timerRef.current);
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
      }
    };
  }, []);

  // Stop recording early or when the 30-second safety cap expires.
  function stopRecording() {
    if (timerRef.current) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      recorderRef.current.stop();
    }
    setIsRecording(false);
  }

  // Request mic permission, record up to 30s, and transcribe locally on stop.
  async function startRecording() {
    if (disabled || isTranscribing) return;
    // Fail gracefully if the browser lacks MediaRecorder support.
    if (!window.navigator.mediaDevices?.getUserMedia || typeof window.MediaRecorder === "undefined") {
      onError?.("Microphone recording is not supported in this browser. Please type your message.");
      return;
    }

    onError?.("");
    try {
      const stream = await window.navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      chunksRef.current = [];

      const recorder = new window.MediaRecorder(stream);
      recorderRef.current = recorder;

      recorder.ondataavailable = (event) => {
        if (event.data && event.data.size > 0) {
          chunksRef.current.push(event.data);
        }
      };

      // Release hardware mic immediately once recording stops.
      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        streamRef.current = null;

        const blob = new window.Blob(chunksRef.current, { type: recorder.mimeType || "audio/webm" });
        chunksRef.current = [];

        if (blob.size === 0) {
          onError?.("Recording was empty. Please type your message.");
          return;
        }

        // Send audio to local faster-whisper endpoint; never auto-submit chat.
        setIsTranscribing(true);
        try {
          const res = await transcribeAudio(blob, language);
          if (res?.transcript) {
            onTranscript?.(res.transcript);
          } else {
            onError?.("No speech detected. Please type your message.");
          }
        } catch (err) {
          onError?.(err.message || "Could not transcribe audio. Please type your message.");
        } finally {
          setIsTranscribing(false);
        }
      };

      // Enforce 30s maximum recording duration via 1-second countdown.
      recorder.start();
      setIsRecording(true);
      setSecondsLeft(MAX_RECORD_SECONDS);

      timerRef.current = window.setInterval(() => {
        setSecondsLeft((prev) => {
          if (prev <= 1) {
            stopRecording();
            return 0;
          }
          return prev - 1;
        });
      }, 1000);
    } catch {
      onError?.("Microphone permission denied or unavailable. Please type your message.");
    }
  }

  return (
    <div style={{ display: "inline-flex", gap: "6px", alignItems: "center", flexWrap: "wrap" }}>
      <select
        aria-label="Voice language"
        value={language}
        disabled={isRecording || isTranscribing || disabled}
        onChange={(e) => onLanguageChange?.(e.target.value)}
        className="ghost-btn"
        style={{ padding: "8px 10px", fontSize: "0.82rem", borderRadius: "999px" }}
      >
        <option value="en">English</option>
        <option value="hi">Hindi</option>
        <option value="mr">Marathi</option>
      </select>

      {showMic && (
        <button
          type="button"
          className="ghost-btn"
          disabled={disabled || isTranscribing}
          onClick={isRecording ? stopRecording : startRecording}
          aria-label={isRecording ? "Stop voice recording" : "Start voice recording"}
          style={{
            padding: "8px 14px",
            fontSize: "0.82rem",
            borderColor: isRecording ? "#ea7352" : undefined,
            color: isRecording ? "#ea7352" : undefined
          }}
        >
          {isTranscribing
            ? "Transcribing..."
            : isRecording
              ? `Stop Mic (${secondsLeft}s)`
              : "Mic"}
        </button>
      )}
    </div>
  );
}
