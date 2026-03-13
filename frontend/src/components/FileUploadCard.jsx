import { useRef, useState } from "react";
import { startRun, uploadCsv } from "../api/runsApi";

function FileUploadCard({ onUploaded, onStarted, onResetRunState, currentRun }) {
  const inputRef = useRef(null);

  const [selectedFile, setSelectedFile] = useState(null);
  const [uploadResult, setUploadResult] = useState(null);
  const [isUploading, setIsUploading] = useState(false);
  const [isStarting, setIsStarting] = useState(false);
  const [isDragging, setIsDragging] = useState(false);
  const [error, setError] = useState("");

  const isRunning = currentRun?.status === "running";
  const isCompleted = currentRun?.status === "completed";
  const isRunActive = isRunning || isCompleted;

  const handleAutoUpload = async (file) => {
    if (!file) return;

    try {
      setIsUploading(true);
      setError("");
      setUploadResult(null);

      const result = await uploadCsv(file);
      setUploadResult(result);

      if (onUploaded) onUploaded(result);
    } catch (err) {
      setError(err.message || "Upload failed.");
    } finally {
      setIsUploading(false);
    }
  };

  const handleFileSelected = async (file) => {
    if (!file) return;

    if (!file.name.toLowerCase().endsWith(".csv")) {
      setError("Only CSV files are allowed.");
      return;
    }

    if (onResetRunState) onResetRunState();

    setSelectedFile(file);
    setUploadResult(null);
    setError("");

    await handleAutoUpload(file);
  };

  const handleInputChange = async (event) => {
    const file = event.target.files?.[0] || null;
    await handleFileSelected(file);
  };

  const handleDrop = async (event) => {
    event.preventDefault();
    event.stopPropagation();
    setIsDragging(false);

    if (isRunning) return;

    const file = event.dataTransfer.files?.[0] || null;
    await handleFileSelected(file);
  };

  const handleDragOver = (event) => {
    event.preventDefault();
    event.stopPropagation();
    if (!isRunning) setIsDragging(true);
  };

  const handleDragLeave = (event) => {
    event.preventDefault();
    event.stopPropagation();
    setIsDragging(false);
  };

  const handleConfirmRun = async () => {
    if (!uploadResult?.run_id) return;
    if (isRunActive) return;

    try {
      setIsStarting(true);
      const startedRun = await startRun(uploadResult.run_id);
      if (onStarted) onStarted(startedRun);
    } catch (err) {
      setError(err.message || "Failed to start run.");
    } finally {
      setIsStarting(false);
    }
  };

  const handlePickFile = () => {
    if (isRunning) return;
    inputRef.current?.click();
  };

  return (
    <section className="card upload-card">
      <div className="card-header">
        <div>
          <h2>Upload CSV</h2>
          <p className="muted-text">
            Drag & drop your CSV file here, or click to select.
          </p>
        </div>
      </div>

      <div
        className={`upload-dropzone ${isDragging ? "drag-active" : ""} ${
          isRunning ? "disabled" : ""
        }`}
        onClick={handlePickFile}
        onDrop={handleDrop}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".csv"
          onChange={handleInputChange}
          disabled={isRunning}
          className="file-input"
        />

        <span className="upload-title">
          {isUploading
            ? "Checking file..."
            : isDragging
            ? "Drop file here"
            : "Drag & Drop CSV file here"}
        </span>

        <span className="upload-hint">
          {selectedFile ? selectedFile.name : "or click to browse"}
        </span>
      </div>

      {uploadResult && (
        <div className="file-meta-grid">
          <div className="meta-item">
            <span className="meta-label">Input strings</span>
            <span className="meta-value">{uploadResult.input_count}</span>
          </div>

          <div className="meta-item">
            <span className="meta-label">Status</span>
            <span className="meta-value">
              {currentRun?.status || uploadResult.status}
            </span>
          </div>
        </div>
      )}

      <div className="action-row top-gap">
        <button
          type="button"
          className="primary-button"
          onClick={handleConfirmRun}
          disabled={!uploadResult || isStarting || isUploading || isRunActive}
        >
          {isStarting
            ? "Starting..."
            : isRunActive
            ? "Run Started"
            : "Confirm Run"}
        </button>
      </div>

      {error && <div className="alert alert-error top-gap">{error}</div>}
    </section>
  );
}

export default FileUploadCard;
