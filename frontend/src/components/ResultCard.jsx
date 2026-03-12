import { getDownloadUrl } from "../api/runsApi";
import { formatDuration } from "../utils/timeUtils";

function ResultCard({ runStatus }) {
  if (!runStatus || runStatus.status !== "completed") {
    return null;
  }

  return (
    <section className="card">
      <div className="card-header">
        <div>
          <h2>Result</h2>
          <p className="muted-text">
            Your glossary file has been generated successfully.
          </p>
        </div>
      </div>

      <div className="result-grid">
        <div className="meta-item">
          <span className="meta-label">Started at</span>
          <span className="meta-value">{runStatus.started_at || "-"}</span>
        </div>

        <div className="meta-item">
          <span className="meta-label">Finished at</span>
          <span className="meta-value">{runStatus.finished_at || "-"}</span>
        </div>

        <div className="meta-item">
          <span className="meta-label">Total runtime</span>
          <span className="meta-value">{formatDuration(runStatus.duration_seconds)}</span>
        </div>

        <div className="meta-item">
          <span className="meta-label">Output terms</span>
          <span className="meta-value">{runStatus.output_count ?? "-"}</span>
        </div>

        <div className="meta-item result-grid-span">
          <span className="meta-label">Output file</span>
          <span className="meta-value">{runStatus.output_file || "-"}</span>
        </div>
      </div>

      <div className="action-row top-gap">
        <a
          className="primary-link"
          href={getDownloadUrl(runStatus.run_id)}
          target="_blank"
          rel="noreferrer"
        >
          Download Final CSV
        </a>
      </div>
    </section>
  );
}

export default ResultCard;