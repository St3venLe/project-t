const form = document.querySelector("#jobForm");
const jobsEl = document.querySelector("#jobs");
const healthEl = document.querySelector("#health");
const clearLog = document.querySelector("#clearLog");
const jobs = new Map();

async function checkHealth() {
  try {
    const response = await fetch("/health");
    const data = await response.json();
    healthEl.textContent = data.status === "ok" ? "Ready" : "Offline";
    healthEl.classList.toggle("ok", data.status === "ok");
  } catch {
    healthEl.textContent = "Offline";
  }
}

function renderJobs() {
  jobsEl.innerHTML = "";
  for (const [jobId, job] of jobs) {
    const node = document.createElement("article");
    node.className = "job";
    const status = job.status || "unknown";
    node.innerHTML = `
      <div class="job-title">
        <span>${jobId}</span>
        <span class="job-status ${status}">${status}</span>
      </div>
      <pre>${escapeHtml(JSON.stringify(job, null, 2))}</pre>
    `;
    jobsEl.prepend(node);
  }
}

function escapeHtml(value) {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

async function pollJob(jobId) {
  const response = await fetch(`/jobs/${jobId}`);
  const data = await response.json();
  jobs.set(jobId, data);
  renderJobs();
  if (!["complete", "failed", "unknown"].includes(data.status)) {
    window.setTimeout(() => pollJob(jobId), 2000);
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const formData = new FormData(form);
  const payload = {
    source: formData.get("source"),
    clips: Number(formData.get("clips") || 3),
    render: document.querySelector("#render").checked,
    captions: document.querySelector("#captions").checked,
  };

  const response = await fetch("/jobs", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await response.json();
  jobs.set(data.job_id, data);
  renderJobs();
  pollJob(data.job_id);
});

clearLog.addEventListener("click", () => {
  jobs.clear();
  renderJobs();
});

checkHealth();

