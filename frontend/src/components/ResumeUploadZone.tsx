import { useCallback, useRef, useState } from "react";
import { uploadResume } from "../api/resumes";
import type { ApiErrorPayload } from "../api/client";
import type { ResumeUploadResponse } from "../types";
import { validateResumeFile } from "../utils/validateResumeFile";
import ExtractionResultsPanel from "./ExtractionResultsPanel";
import "./ResumeUploadZone.css";

type UploadState = "idle" | "uploading" | "success" | "error";

interface ResumeUploadZoneProps {
  onSuccess?: (result: ResumeUploadResponse) => void;
}

/**
 * Drag-and-drop + button upload → POST /api/v1/resumes/upload
 */
export default function ResumeUploadZone({ onSuccess }: ResumeUploadZoneProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragOver, setDragOver] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [candidateName, setCandidateName] = useState("");
  const [email, setEmail] = useState("");
  const [state, setState] = useState<UploadState>("idle");
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ResumeUploadResponse | null>(null);

  const pickFile = useCallback((file: File | undefined) => {
    if (!file) return;
    const check = validateResumeFile(file);
    if (!check.valid) {
      setError(check.error ?? "Invalid file");
      setSelectedFile(null);
      setState("error");
      return;
    }
    setError(null);
    setSelectedFile(file);
    setState("idle");
    setResult(null);
  }, []);

  const onDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setDragOver(false);
      pickFile(e.dataTransfer.files[0]);
    },
    [pickFile]
  );

  async function handleUpload() {
    if (!selectedFile) {
      setError("Please select a PDF or DOCX file.");
      setState("error");
      return;
    }

    setState("uploading");
    setError(null);
    setResult(null);

    try {
      const response = await uploadResume(
        selectedFile,
        candidateName || undefined,
        email || undefined
      );
      setResult(response);
      setState("success");
      onSuccess?.(response);
    } catch (err) {
      const apiErr = err as ApiErrorPayload;
      setError(apiErr.message ?? "Upload failed");
      setState("error");
    }
  }

  return (
    <div className="upload-zone">
      <div
        className={`drop-area ${dragOver ? "drag-over" : ""} ${selectedFile ? "has-file" : ""}`}
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={onDrop}
        onClick={() => inputRef.current?.click()}
        role="button"
        tabIndex={0}
        onKeyDown={(e) => e.key === "Enter" && inputRef.current?.click()}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
          hidden
          onChange={(e) => pickFile(e.target.files?.[0])}
        />
        {selectedFile ? (
          <>
            <p className="drop-title">{selectedFile.name}</p>
            <p className="drop-hint">
              {(selectedFile.size / 1024).toFixed(1)} KB — click or drop to replace
            </p>
          </>
        ) : (
          <>
            <p className="drop-title">Drag & drop your resume</p>
            <p className="drop-hint">PDF or DOCX, max 10 MB — or click to browse</p>
          </>
        )}
      </div>

      <div className="upload-fields">
        <label>
          Name (optional)
          <input
            type="text"
            value={candidateName}
            onChange={(e) => setCandidateName(e.target.value)}
            placeholder="Overrides parsed name"
          />
        </label>
        <label>
          Email (optional)
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="Overrides parsed email"
          />
        </label>
      </div>

      <button
        type="button"
        className="btn-primary"
        onClick={handleUpload}
        disabled={state === "uploading" || !selectedFile}
      >
        {state === "uploading" ? "Uploading & parsing…" : "Upload Resume"}
      </button>

      {state === "uploading" && (
        <div className="status-banner loading" role="status">
          Sending file to backend and extracting text…
        </div>
      )}

      {state === "error" && error && (
        <div className="status-banner error" role="alert">
          {error}
        </div>
      )}

      {state === "success" && result && (
        <div className="upload-result" role="status">
          <h3>Upload successful</h3>
          <dl className="result-meta">
            <div>
              <dt>Resume ID</dt>
              <dd>{result.resume_id}</dd>
            </div>
            <div>
              <dt>File</dt>
              <dd>{result.filename}</dd>
            </div>
            <div>
              <dt>Pages</dt>
              <dd>{result.pages}</dd>
            </div>
            <div>
              <dt>Status</dt>
              <dd>{result.status}</dd>
            </div>
          </dl>

          {result.extracted_details.extraction_meta?.overall_confidence != null && (
            <p>
              <strong>Confidence:</strong>{" "}
              {(result.extracted_details.extraction_meta.overall_confidence * 100).toFixed(0)}%
            </p>
          )}

          <ExtractionResultsPanel details={result.extracted_details} />

          <div className="preview-box">
            <h4>Text preview</h4>
            <pre>{result.text_preview}</pre>
          </div>
        </div>
      )}
    </div>
  );
}
