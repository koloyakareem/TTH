# 🎯 TapToHunt (TTH)
**An Autonomous AI Bug Bounty Hunter & Live Web Dashboard**

TapToHunt is an advanced, AI-driven reconnaissance and vulnerability hunting framework. Powered by OpenCode and DeepSeek, it automates subdomain enumeration, live host detection, Nuclei scanning, and OOB (Out-of-Band) testing via Burp Suite Pro. It comes with a beautiful, real-time FastAPI web dashboard to monitor and orchestrate your hunts.

---

## ✨ Features

- **🤖 Autonomous AI Agent:** Uses OpenCode to read playbooks, run terminal tools, and verify findings.
- **🕸️ Live Web Dashboard:** A sleek, dark-mode UI to launch hunts, view live console logs, and browse findings.
- **🎯 Automated Recon:** Seamlessly integrates subfinder and httpx.
- **🛡️ Vulnerability Scanning:** Runs nuclei with custom templates.
- **💥 OOB Integration:** Uses Burp Suite Pro MCP to generate Collaborator payloads for Blind SSRF, XXE, and SQLi.
- **🧠 Learning Engine:** Saves notes, requests, and responses locally to avoid false positives and build a knowledge base.

---

## 🛠️ Prerequisites

Before you begin, ensure you have the following installed on your Linux/macOS machine:

1.  **Python 3.10+**
2.  **OpenCode CLI** (See https://opencode.ai)
3.  **ProjectDiscovery Tools**:
    go install -v github.com/projectdiscovery/subfinder/v2/cmd/subfinder@latest
    go install -v github.com/projectdiscovery/httpx/cmd/httpx@latest
    go install -v github.com/projectdiscovery/nuclei/v3/cmd/nuclei@latest

4.  *(Optional but recommended)* **Burp Suite Professional** (for Collaborator payloads).

---

## 🚀 Quick Start

### 1. Clone the Repository
git clone https://github.com/koloyakareem/TTH.git
cd TTH

### 2. Run the Installer
This script will automatically install the required Python dependencies (fastapi, uvicorn, etc.) and make the launch scripts executable.
cd dashboard
./install.sh

### 3. Launch the Dashboard
Start the server. It will automatically open in your default web browser.
./run.sh

*(If you are in the root folder, you can also run ./dashboard/run.sh)*

**The dashboard will be available at:**
👉 **http://127.0.0.1:8777**

---

## 🕹️ How to Use

1.  **Set your Target:** Type your target domain (e.g., example.com) or a specific lab URL into the **SCOPE / TARGET** box at the top.
2.  **Choose an Action:** Click a tile on the left side:
    *   **Recon:** Runs subfinder and httpx.
    *   **Scan:** Runs nuclei for high/critical vulnerabilities.
    *   **Hunt:** A full end-to-end workflow (Recon -> Scan -> AI Verification).
    *   **Report:** Generates a professional markdown report from saved evidence.
3.  **Monitor Live:** Watch the AI execute commands in real-time in the **Live Console**.
4.  **Review Findings:** Click the **Findings** tab on the right to view saved evidence, notes, and reports.
5.  **Stop a Job:** Click the **STOP** button next to the Live Console to kill a running task.

---

## 📂 Project Structure

- .opencode/commands/ - AI custom commands (recon, scan, hunt, etc.).
- dashboard/ - The FastAPI backend and HTML/CSS/JS frontend.
- skills/ - Vulnerability playbooks (XSS, SQLi, etc.).
- memory/ - The AI's brain (False Positive DB, Context Ledger).
- testing/ - Where all scan results, requests, and evidence are saved.

---

## ⚠️ Legal Disclaimer

This tool is for educational purposes and authorized bug bounty hunting only. Do not use TapToHunt against targets you do not have explicit permission to test. The creators are not responsible for any misuse or damage caused by this tool.


This tool is for educational purposes and authorized bug bounty hunting only. Do not use TapToHunt against targets you do not have explicit permission to test. The creators are not responsible for any misuse or damage caused by this tool.
