import { useEffect, useState } from "react";
import { getRunStatus } from "./api/runsApi";
import FileUploadCard from "./components/FileUploadCard";
import RunProgressCard from "./components/RunProgressCard";
import ResultCard from "./components/ResultCard";
import "./styles.css";

function App() {
  const [error, setError] = useState("");
  const [uploadedRun, setUploadedRun] = useState(null);
  const [currentRun, setCurrentRun] = useState(null);

  useEffect(() => {
    if (!currentRun?.run_id) {
      return;
    }

    const intervalId = setInterval(async () => {
      try {
        const latestStatus = await getRunStatus(currentRun.run_id);
        setCurrentRun(latestStatus);

        if (latestStatus.status === "completed" || latestStatus.status === "failed") {
          clearInterval(intervalId);
        }
      } catch (err) {
        setError(err.message || "Failed to fetch run status.");
        clearInterval(intervalId);
      }
    }, 2000);

    return () => clearInterval(intervalId);
  }, [currentRun?.run_id]);

  const handleResetRunState = () => {
    setUploadedRun(null);
    setCurrentRun(null);
    setError("");
  };

  return (
    <div className="page-shell">
      <div className="page-container">
        <header className="page-header">
          <div>
            <h1>Glossary Tool</h1>
            <p className="page-subtitle">
              Upload a CSV file, review the detected input count, then run glossary generation.
            </p>
          </div>

          <div className="header-right">
            <a
              className="manual-link"
              href="https://docs.google.com/spreadsheets/d/1-_fflSjp7bdBULw6B-Pq9OJaASIRzCNGxqTV5b8_nEI/edit?gid=0#gid=0"
              target="_blank"
              rel="noreferrer"
            >
              Manual
            </a>

          </div>
        </header>

        {error && <div className="alert alert-error">{error}</div>}

        <FileUploadCard
          onUploaded={setUploadedRun}
          onStarted={setCurrentRun}
          onResetRunState={handleResetRunState}
          currentRun={currentRun}
        />

        {currentRun && currentRun.status !== "completed" && (
          <RunProgressCard runStatus={currentRun} />
        )}

        {currentRun && currentRun.status === "completed" && (
          <ResultCard runStatus={currentRun} />
        )}
      </div>
    </div>
  );
}

export default App;