const API = "http://127.0.0.1:8765";
const THREAD_RE = /reddit\.com\/r\/[^/]+\/comments\/([a-z0-9]+)/i;

const targetEl = document.getElementById("target");
const scanBtn = document.getElementById("scan");
const progressEl = document.getElementById("progress");
const logEl = document.getElementById("log");
const openReportEl = document.getElementById("open-report");

async function activeTabUrl() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  return tab && tab.url ? tab.url : "";
}

function logLine(msg) {
  const line = document.createElement("div");
  line.textContent = msg;
  logEl.appendChild(line);
  logEl.scrollTop = logEl.scrollHeight;
}

async function init() {
  const url = await activeTabUrl();
  if (THREAD_RE.test(url)) {
    targetEl.textContent = url;
    scanBtn.disabled = false;
    scanBtn.dataset.url = url;
  }
}

async function startScan() {
  const url = scanBtn.dataset.url;
  scanBtn.disabled = true;
  progressEl.hidden = false;
  logEl.textContent = "";
  openReportEl.hidden = true;

  let scanId;
  try {
    const r = await fetch(`${API}/scan`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ url }),
    });
    if (!r.ok) throw new Error(`server said ${r.status}`);
    scanId = (await r.json()).scan_id;
  } catch (err) {
    logLine(`failed to start: ${err.message}. Is the server running? (bothunter serve)`);
    scanBtn.disabled = false;
    progressEl.hidden = true;
    return;
  }

  const es = new EventSource(`${API}/scan/${scanId}/status`);
  es.onmessage = (event) => {
    logLine(event.data);
    if (event.data === "done") {
      es.close();
      openReportEl.href = `${API}/scan/${scanId}/report`;
      openReportEl.hidden = false;
      progressEl.value = 1;
      scanBtn.disabled = false;
    } else if (event.data.startsWith("error")) {
      es.close();
      scanBtn.disabled = false;
      progressEl.hidden = true;
    }
  };
  es.onerror = () => {
    logLine("status stream closed");
    es.close();
    scanBtn.disabled = false;
  };
}

scanBtn.addEventListener("click", startScan);
init();
