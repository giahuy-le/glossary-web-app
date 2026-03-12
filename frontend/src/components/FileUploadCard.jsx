import { useRef, useState } from "react";
import { startRun, uploadCsv } from "../api/runsApi";

function FileUploadCard({ onUploaded, onStarted, onResetRunState, currentRun }) {
  const inputRef = useRef(null);

  const [selectedFile, setSelectedFile] = useState(null);
  const [uploadResult, setUploadResult] = useState(null);
  const [isUploading, setIsUploading] = useState(false);
  const [isStarting, setIsStarting] = useState(false);
  const [error, setError] = useState("");

  const isRunning = currentRun?.status === "running";
  const isCompleted = currentRun?.status === "completed";
  const isRunActive = isRunning || isCompleted;

  const handleAutoUpload = async (file) => {
    if (!file) {
      return;
    }

    try {
      setIsUploading(true);
      setError("");
      setUploadResult(null);

      const result = await uploadCsv(file);
      setUploadResult(result);

      if (onUploaded) {
        onUploaded(result);
      }
    } catch (err) {
      setError(err.message || "Upload failed.");
    } finally {
      setIsUploading(false);
    }
  };

  const handleFileChange = async (event) => {
    const file = event.target.files?.[0] || null;

    if (!file) {
      return;
    }

    if (onResetRunState) {
      onResetRunState();
    }

    setSelectedFile(file);
    setUploadResult(null);
    setError("");

    await handleAutoUpload(file);
  };

  const handleConfirmRun = async () => {
    if (!uploadResult?.run_id) {
      setError("No run is available to start.");
      return;
    }

    if (isRunActive) {
      return;
    }

    try {
      setIsStarting(true);
      setError("");

      const startedRun = await startRun(uploadResult.run_id);

      if (onStarted) {
        onStarted(startedRun);
      }
    } catch (err) {
      setError(err.message || "Failed to start run.");
    } finally {
      setIsStarting(false);
    }
  };

  const handlePickAnotherFile = () => {
    if (isRunning) {
      return;
    }

    if (onResetRunState) {
      onResetRunState();
    }

    setSelectedFile(null);
    setUploadResult(null);
    setError("");

    if (inputRef.current) {
      inputRef.current.value = "";
      inputRef.current.click();
    }
  };

  return (
    <section className="card upload-card">
      <div className="card-header">
        <div>
          <h2>Upload CSV</h2>
          <p className="muted-text">
            Choose a CSV file. The system will automatically check and count the input strings.
          </p>
        </div>
      </div>

      <div className="upload-panel">
        <label className={`upload-dropzone ${isRunning ? "disabled" : ""}`}>
          <input
            ref={inputRef}
            type="file"
            accept=".csv"
            onChange={handleFileChange}
            disabled={isRunning}
            className="file-input"
          />
          <span className="upload-title">
            {isUploading ? "Checking file..." : "Click to choose a CSV file"}
          </span>
          <span className="upload-hint">
            {selectedFile ? selectedFile.name : "Only .csv files are supported"}
          </span>
        </label>

        {selectedFile && (
          <div className="file-meta-grid">
            <div className="meta-item">
              <span className="meta-label">Selected file</span>
              <span className="meta-value">{selectedFile.name}</span>
            </div>

            {uploadResult && (
              <>
                <div className="meta-item">
                  <span className="meta-label">Input strings</span>
                  <span className="meta-value">{uploadResult.input_count}</span>
                </div>

                <div className="meta-item">
                  <span className="meta-label">Status</span>
                  <span className="meta-value">{currentRun?.status || uploadResult.status}</span>
                </div>
              </>
            )}
          </div>
        )}

        <div className="action-row">
          <button
            type="button"
            className="secondary-button"
            onClick={handlePickAnotherFile}
            disabled={isRunning}
          >
            Change file
          </button>

          <button
            type="button"
            className="primary-button"
            onClick={handleConfirmRun}
            disabled={!uploadResult || isStarting || isUploading || isRunActive}
          >
            {isStarting ? "Starting..." : isRunActive ? "Run Started" : "Run"}
          </button>
        </div>

        {error && <div className="alert alert-error">{error}</div>}
      </div>
    </section>
  );
}

export default FileUploadCard;