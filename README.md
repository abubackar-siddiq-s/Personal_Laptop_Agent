# LAPTOP AI — Personal Windows AI Assistant
### Complete Technical & User Guide (Phase 6 Production Release)

LAPTOP AI is an intelligent, local-first Windows personal AI assistant engineered for lightweight execution on Windows 10/11 workstations (optimized for dual-core Intel Core i5-6300U, 8 GB RAM, and SSD storage).

It integrates React 18, TypeScript, and Vite with a high-performance Python FastAPI backend, local SQLite persistence (WAL mode), multi-provider cloud inference (Google Gemini, Groq, OpenRouter), and deep Windows desktop automation, visual intelligence, file intelligence, and proactive assistance subsystems.

---

## 1. System Architecture & Hardware Footprint

```mermaid
flowchart TD
    UI[React 18 + Vite Cockpit (127.0.0.1:5173)] <-->|HTTP + Session Token| API[FastAPI Backend (127.0.0.1:8000)]
    
    subgraph CoreEngine [Core Backend Engine]
        API <--> ApprovalGate[Cryptographic Approval Lifecycle]
        API <--> EmerStop[Global Emergency Stop Barrier]
        API <--> OpenJarvis[OpenJarvis Intelligence Per Watt Router]
        API <--> AutomationEngine[Automation Center Execution Engine]
        API <--> Scheduler[APScheduler Persistent Background Engine]
    end

    subgraph AutomationSubsystem [Automation Subsystem]
        AutomationEngine <--> WorkflowManager[Workflow & Trigger Manager]
        AutomationEngine <--> VisualBuilder[Visual Workflow Builder / React Flow]
        AutomationEngine <--> GmailService[Gmail OAuth 2.0 Draft Service]
        AutomationEngine <--> FileOrganize[Downloads Folder Auto-Organizer]
        AutomationEngine <--> WindowsControl[PyAutoGUI & Window Manager]
        AutomationEngine <--> DevAssistant[Developer Git & CI Assistant]
    end

    subgraph InferenceProviders [Zero-Downtime Multi-Key Vault]
        OpenJarvis --> Groq[Groq Llama 3.3 / GPT-OSS 20B (Primary)]
        Groq -->|429 Rate Limit| Gemini[Google Gemini 2.5 Flash (Fallback)]
        Gemini -->|Quota Cap| OpenRouter[OpenRouter Auto Gateway (Backup)]
    end

    subgraph Storage [Local Persistence (WAL Mode)]
        API <--> DB[(SQLite database: laptop_ai.db)]
        DB <--> JarvisTraces[(Continuous Learning: jarvis_traces)]
        DB <--> AutoWorkflows[(automation_workflows / executions)]
    end
```

### Verified Target Hardware Measurements
- **Target Workstation**: Intel Core i5-6300U @ 2.40GHz (2 Cores, 4 Threads), 8 GB RAM, Windows 10 Pro
- **Backend Idle Memory**: **52.1 MB** RSS
- **Active Memory (OCR + Indexing)**: **63.5 MB** RSS
- **Idle CPU Usage**: **0.0%**
- **Startup Time**: **1.19 seconds**
- **Database Size**: **2.28 MB** (WAL: ~8 KB)
- **Local Neural Model Dependency**: **Zero** (no Docker, no Ollama, no LM Studio)

---

## 2. Installation & Quickstart

### Prerequisites
1. Windows 10 (version 1903+) or Windows 11.
2. Python 3.11 or 3.12 (64-bit).
3. Node.js 20+ and npm.
4. Active API key from at least one supported provider:
   - Google Gemini: [Google AI Studio](https://aistudio.google.com/)
   - Groq: [Groq Console](https://console.groq.com/)
   - OpenRouter: [OpenRouter Keys](https://openrouter.ai/keys)

### One-Click Installation
Open PowerShell as an Administrator or regular user:
```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\install.ps1
```
This automatically configures the Python virtual environment (`backend/.venv`), installs dependencies, sets up Playwright Chromium, and installs frontend npm packages.

### Starting LAPTOP AI
```powershell
.\scripts\start.ps1
```
The startup script launches:
- **FastAPI Backend**: `http://127.0.0.1:8000` (Swagger docs: `http://127.0.0.1:8000/docs`)
- **Vite React UI**: `http://127.0.0.1:5173`

---

## 3. Configuration & Inference Setup

LAPTOP AI persists environment configuration in `backend/.env`. You can configure keys directly in the dashboard **Models** tab or by editing `backend/.env`:

```ini
# Primary Inference Providers
GEMINI_API_KEY=AIzaSy...
GROQ_API_KEY=gsk_...
OPENROUTER_API_KEY=sk-or-v1-...

# Rate-Limit & Fallback Configuration
AUTO_PROVIDER_FALLBACK=true
FALLBACK_PROVIDER=gemini
FALLBACK_MODEL=gemini-2.5-flash
```

### Supported Models & Providers
1. **Google Gemini**:
   - `gemini-2.5-flash` (Recommended for multimodal screen analysis, document questions, and complex tasks)
   - `gemini-2.5-pro`
2. **Groq**:
   - `llama-3.3-70b-versatile` (High speed text reasoning)
   - `openai/gpt-oss-20b` (Bounded TPM usage)
3. **OpenRouter**:
   - `openrouter/auto` (Flexible multi-model fallback)

---

## 4. Complete Cockpit Feature Guide & Automation Center

LAPTOP AI features an ultra-sleek, deep dark (`#000000`) unified cockpit dashboard accessible at `http://127.0.0.1:5173`:

### 1. Laptop Live & Control
- **Live Screen Streaming**: 2-second auto-refreshing feed of your physical desktop display.
- **Direct Interactive Clicks**: Click anywhere on the live preview to execute real mouse clicks on your laptop screen.
- **Active Window Deck**: Focus open applications, toggle stacked vs. split layouts, and type text or hotkeys (`Win+D`, `Alt+Tab`, `Enter`).
- **Screen OCR**: WinRT hardware-accelerated text extraction directly from the display.

### 2. Chat Only (ChatGPT-Level Interface)
- Clean, minimal single-page interface with a fixed bottom composer.
- Smooth auto-scrolling message stream with full Markdown and syntax-highlighted code rendering.
- Quick preset chips (*🎓 CGPA & Profile*, *💻 Switch to Laptop View*, *🚀 Open abubackar.vercel.app*).
- In-chat human approval cards for consequential actions without leaving the conversation.
- Developer fallback logs (`⚡ Switched to Gemini`) are hidden from the UI and logged to the server terminal.

### 3. Automation Center & Visual Workflow Builder
A centralized automation cockpit powered by `@xyflow/react` and an asynchronous Python execution engine (`/api/v1/automations`):
- **Visual Workflow Builder**: Drag-and-drop node graph canvas supporting:
  - **Trigger Nodes**: Schedule (cron/interval), File event, New email, Manual execution, Webhooks.
  - **Condition Nodes**: If/Else, string contains, file extension, numeric comparison, AI classification.
  - **AI Nodes**: Summarize, classify, extract structured data, generate reply, generate code (routed via OpenJarvis multi-key engine).
  - **Action Nodes**: Create Gmail drafts, move/rename files, launch apps, open URLs, execute CodeAct Python, desktop notifications, Git commits.
- **Email Assistant (Gmail OAuth 2.0)**:
  - Triage inbox messages, classify urgency, and generate professional reply drafts with one click.
  - **Draft-Only Safety**: Defaults to creating drafts in your Gmail account; never sends without explicit human approval.
- **Windows & File Automation**:
  - Automatically organize `Downloads` into categorized subfolders (PDFs, Pictures, Archives) with SHA-256 deduplication and atomic rollback.
  - System telemetry monitors for CPU, RAM, and disk utilization.
- **Productivity & Developer Tools**:
  - Coursework deadline extractor from PDFs/syllabi for Kongu Engineering College.
  - Developer CI assistant: runs unit tests, analyzes stack traces, and drafts conventional Git commits.
  - Read-only monthly expense categorizer for bank statements.
- **Pre-Built Templates**:
  - 1. *Smart Email Assistant*
  - 2. *Daily AI Morning Briefing*
  - 3. *Downloads Folder Organizer*
  - 4. *Assignment Deadline Extractor*
  - 5. *Developer Git & CI Assistant*
  - 6. *Monthly Expense & Finance Analyzer*
- **Execution History & Approvals**: Real-time execution stream with step durations, model telemetry, and approval cards.

### 4. OpenJarvis Engine & Continuous Learning
- **Intelligence Per Watt Hardware Profiler**: Auto-detects Intel i5-6300U processor, RAM, and local Ollama daemon, routing tasks into Tier 1 (Instant), Tier 2 (System Control), or Tier 3 (CodeAct/Multimodal).
- **Continuous Learning Memory (`jarvis_traces`)**: Logs every execution, latency, and lesson into SQLite, dynamically injecting few-shot hints into future system prompts.
- **CodeAct 1-Turn Python Sandbox**: Runs Python snippets (`math`, `re`, `json`, `datetime`, `statistics`) in an isolated sandbox in `< 3 ms`.

### 5. Browser Workspace
- Native Windows desktop launcher: opens any URL directly in Chrome/Edge on your monitor, bypassing bot-detection challenges.
- Integrated DuckDuckGo search engine with one-click screen launching.

### 6. Files & Knowledge
- Automatic parser for `Downloads/Resume.pdf`.
- FTS5 local document search across user folders.

### 7. Profile & Memory Dossier
- Persistent user dossier preloaded with your background: Abubackar Siddiq S, Kongu Engineering College (CGPA 8.42), AnaMetrix, WallSticks, D2C, Civic Issue Reporting System.
- Dynamic episodic memory with real-time fact additions and deletion.

### 8. Multi-Key Autonomous Failover Matrix
- Zero-downtime inference pipeline auto-rotating across Groq (Primary), Google Gemini (Instant Fallback), and OpenRouter (Emergency Backup).

### 13. Settings
- User preferences, working hours, and engine toggles.

### 14. System
- Hardware utilization gauges (CPU, RAM, Disks, Battery).
- Allowlisted terminal diagnostic utility.

---

## 5. Security Architecture & Controls

1. **Local API Session Security**:
   - Backend requires requests to originate from loopback (`127.0.0.1`, `::1`).
   - Web requests must match allowed local origins (`http://127.0.0.1:5173`, `http://127.0.0.1:8000`).
   - State-changing requests enforce a 64-character session token (`X-Session-Token` or `laptop_ai_session` HttpOnly cookie) issued exclusively via `/api/auth/session`.
2. **Approval Gate for Consequential Operations**:
   - Operations that modify the system (process launch, terminal diagnostics, desktop clicks, keystrokes, browser clicks, file moves, quarantines) are classified as `risk="approval"`.
   - Requires explicit user confirmation in the dashboard.
   - Approvals are single-use, expire after 15 minutes, and verify SHA-256 argument hashes against tampering.
3. **Global Emergency Stop**:
   - Immediate halt of all native tools, desktop automation, browser actions, MCP calls, file operations, tasks, scheduler ticks, and reminders.
   - Operates strictly offline via SQLite without requiring any LLM connection.
   - Resuming requires explicit user action and does not automatically re-run blocked operations.
4. **Filesystem Jailing & Path Traversal Prevention**:
   - File actions are restricted strictly to user folders: `Documents`, `Downloads`, `Desktop`.
   - Directory traversal attempts (`../`) and Windows system folders (`C:\Windows`, `C:\Program Files`) are rejected.
5. **Prompt Injection & External Untrusted Data Containment**:
   - External text from OCR, downloaded files, and browser pages is treated as untrusted and screened for instruction injection patterns before ingestion.
6. **Credential Hygiene**:
   - Audit logs, tool outputs, and assistant profiles automatically redact API keys, tokens, and credentials.

---

## 6. Troubleshooting & Operations

### Database Backup & Restore
The SQLite database is located at `backend/laptop_ai.db`.
- **Backup**:
  ```powershell
  Copy-Item "backend/laptop_ai.db" "backend/laptop_ai_backup.db"
  ```
- **Restore**:
  Stop the backend process (`Stop-Process -Name python`), copy the backup file back to `backend/laptop_ai.db`, and restart.

### Resetting Emergency Stop via CLI
If the backend is in an emergency stop state and the dashboard is inaccessible:
```powershell
backend\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0, 'backend'); from app.core.emergency import clear_emergency_stop; clear_emergency_stop()"
```

### Common Issues
- **Port 8000 or 5173 in use**: Check running processes with `Get-Process -Id (Get-NetTCPConnection -LocalPort 8000).OwningProcess` and terminate if stale.
- **Provider Rate Limits (HTTP 429)**: Enable **Auto Provider Fallback** in Settings to automatically route queries to Google Gemini 2.5 Flash when Groq hits its 8,000 TPM limit.
- **COM Initialization Warnings on Windows**: `pywinauto` STA COM threading warnings are normal during UI Automation discovery and do not impact reliability.
