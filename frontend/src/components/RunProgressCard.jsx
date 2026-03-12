function RunProgressCard({ runStatus }) {
  if (!runStatus) {
    return null;
  }

  return (
    <section className="card">
      <div className="card-header">
        <div>
          <h2>Processing</h2>
          <p className="muted-text">
            Your glossary file is being generated. Please keep this page open.
          </p>
        </div>
      </div>

      <div className="progress-summary">
        <div className="progress-main-value">{runStatus.progress}%</div>
        <div className="progress-meta">
          <p><strong>Status:</strong> {runStatus.status}</p>
          <p><strong>Started at:</strong> {runStatus.started_at || "-"}</p>
          <p><strong>Estimated finish:</strong> {runStatus.estimated_finish_at || "-"}</p>
        </div>
      </div>

      <div className="progress-bar">
        <div
          className="progress-fill"
          style={{ width: `${runStatus.progress}%` }}
        />
      </div>

      {runStatus.status === "failed" && (
        <div className="alert alert-error top-gap">
          {runStatus.error_message || "Unknown error"}
        </div>
      )}
    </section>
  );
}

export default RunProgressCard;