export function formatDuration(seconds) {
  if (seconds === null || seconds === undefined) {
    return "-";
  }

  const total = Number(seconds);
  if (Number.isNaN(total) || total < 0) {
    return "-";
  }

  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const secs = total % 60;

  if (hours > 0) {
    return `${hours}h ${minutes}m ${secs}s`;
  }

  if (minutes > 0) {
    return `${minutes}m ${secs}s`;
  }

  return `${secs}s`;
}