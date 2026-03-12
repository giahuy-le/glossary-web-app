const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

export async function checkBackendHealth() {
  const response = await fetch(`${API_BASE_URL}/api/runs/health`);

  if (!response.ok) {
    throw new Error("Cannot connect to backend");
  }

  return response.json();
}

export async function uploadCsv(file) {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetch(`${API_BASE_URL}/api/runs/upload`, {
    method: "POST",
    body: formData,
  });

  if (!response.ok) {
    throw new Error("Upload failed");
  }

  return response.json();
}

export async function startRun(runId) {
  const response = await fetch(`${API_BASE_URL}/api/runs/${runId}/start`, {
    method: "POST",
  });

  if (!response.ok) {
    throw new Error("Failed to start run");
  }

  return response.json();
}

export async function getRunStatus(runId) {
  const response = await fetch(`${API_BASE_URL}/api/runs/${runId}/status`);

  if (!response.ok) {
    throw new Error("Failed to get run status");
  }

  return response.json();
}

export function getDownloadUrl(runId) {
  return `${API_BASE_URL}/api/runs/${runId}/download`;
}