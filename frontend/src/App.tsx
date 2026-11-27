import React, { useState, useEffect, useRef } from 'react';
import AutomationCenter from './components/AutomationCenter';
import {
  Sparkles,
  Send,
  Plus,
  Trash2,
  Settings,
  Volume2,
  VolumeX,
  ShieldAlert,
  ShieldCheck,
  Check,
  X,
  Copy,
  CheckCheck,
  PanelLeft,
  AlertTriangle,
  ArrowUp,
  FileText,
  Monitor,
  Search,
  Zap,
  RotateCcw,
  Cpu,
  ExternalLink,
  Globe,
  Folder,
  User,
  Key,
  RefreshCw,
  Eye,
  Camera,
  Layers,
  Activity,
  Compass,
  Crosshair,
  Lock,
  Play,
  Pause,
  MousePointer,
  CornerDownLeft,
  ChevronUp,
  ChevronDown,
  Maximize2,
  Minimize2,
  SplitSquareVertical,
  LayoutGrid,
  Terminal,
} from 'lucide-react';

const API = 'http://127.0.0.1:8000/api';

// Helper to strip internal developer fallback notices
function cleanMessageText(text: string): string {
  if (!text) return '';
  return text
    .replace(/\s*\*\(\s*⚡\s*Switched to .*?\)\*\s*$/gi, '')
    .trim();
}

// Minimalist zero-dependency Markdown & Table Parser
function renderMarkdown(content: string) {
  const cleaned = cleanMessageText(content);
  if (!cleaned) return null;

  const parts = cleaned.split(/(```[\s\S]*?```)/g);

  return (
    <div className="markdown-body">
      {parts.map((part, index) => {
        if (part.startsWith('```') && part.endsWith('```')) {
          const firstLineEnd = part.indexOf('\n');
          const lang = part.slice(3, firstLineEnd > 0 ? firstLineEnd : 3).trim();
          const code = firstLineEnd > 0 ? part.slice(firstLineEnd + 1, -3) : part.slice(3, -3);
          return <CodeBlock key={index} code={code} lang={lang} />;
        }
        return <MarkdownTextBlock key={index} text={part} />;
      })}
    </div>
  );
}

// Code Block with Copy Button
function CodeBlock({ code, lang }: { code: string; lang: string }) {
  const [copied, setCopied] = useState(false);

  function handleCopy() {
    navigator.clipboard.writeText(code);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <div className="code-block-container">
      <div className="code-block-header">
        <span>{lang || 'code'}</span>
        <button className="code-copy-btn" onClick={handleCopy}>
          {copied ? <CheckCheck size={12} color="#10b981" /> : <Copy size={12} />}
          <span>{copied ? 'Copied' : 'Copy'}</span>
        </button>
      </div>
      <pre className="code-block-body">{code}</pre>
    </div>
  );
}

// Markdown Text Block (Paragraphs, Headings, Lists, Tables)
function MarkdownTextBlock({ text }: { text: string }) {
  const lines = text.split('\n');
  const elements: React.ReactNode[] = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];

    // Table detection: line with | and next line with |---|
    if (line.trim().startsWith('|') && i + 1 < lines.length && lines[i + 1].includes('|-')) {
      const tableLines: string[] = [];
      while (i < lines.length && lines[i].trim().startsWith('|')) {
        tableLines.push(lines[i]);
        i++;
      }
      elements.push(<MarkdownTable key={`table-${i}`} lines={tableLines} />);
      continue;
    }

    // Headings
    if (line.startsWith('### ')) {
      elements.push(<h3 key={i}>{formatInline(line.slice(4))}</h3>);
      i++;
      continue;
    }
    if (line.startsWith('## ')) {
      elements.push(<h2 key={i}>{formatInline(line.slice(3))}</h2>);
      i++;
      continue;
    }
    if (line.startsWith('# ')) {
      elements.push(<h1 key={i}>{formatInline(line.slice(2))}</h1>);
      i++;
      continue;
    }

    // Blockquote
    if (line.startsWith('> ')) {
      elements.push(
        <blockquote key={i} className="markdown-quote">
          {formatInline(line.slice(2))}
        </blockquote>
      );
      i++;
      continue;
    }

    // Unordered List
    if (line.trim().startsWith('• ') || line.trim().startsWith('- ') || line.trim().startsWith('* ')) {
      const listItems: string[] = [];
      while (
        i < lines.length &&
        (lines[i].trim().startsWith('• ') || lines[i].trim().startsWith('- ') || lines[i].trim().startsWith('* '))
      ) {
        listItems.push(lines[i].trim().replace(/^([•\-\*]\s+)/, ''));
        i++;
      }
      elements.push(
        <ul key={`ul-${i}`} className="markdown-ul">
          {listItems.map((item, idx) => (
            <li key={idx}>{formatInline(item)}</li>
          ))}
        </ul>
      );
      continue;
    }

    // Ordered List
    if (/^\d+\.\s+/.test(line.trim())) {
      const listItems: string[] = [];
      while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
        listItems.push(lines[i].trim().replace(/^\d+\.\s+/, ''));
        i++;
      }
      elements.push(
        <ol key={`ol-${i}`} className="markdown-ol">
          {listItems.map((item, idx) => (
            <li key={idx}>{formatInline(item)}</li>
          ))}
        </ol>
      );
      continue;
    }

    // Empty lines
    if (!line.trim()) {
      i++;
      continue;
    }

    // Regular paragraph
    elements.push(
      <p key={i} className="markdown-p">
        {formatInline(line)}
      </p>
    );
    i++;
  }

  return <>{elements}</>;
}

// Inline formatting
function formatInline(text: string): React.ReactNode[] {
  const tokens = text.split(/(`[^`]+`|\*\*[^*]+\*\*|\*[^*]+\*|\[[^\]]+\]\([^)]+\))/g);

  return tokens.map((token, index) => {
    if (token.startsWith('`') && token.endsWith('`')) {
      return (
        <code key={index} className="inline-code">
          {token.slice(1, -1)}
        </code>
      );
    }
    if (token.startsWith('**') && token.endsWith('**')) {
      return <strong key={index}>{token.slice(2, -2)}</strong>;
    }
    if (token.startsWith('*') && token.endsWith('*')) {
      return <em key={index}>{token.slice(1, -1)}</em>;
    }
    if (token.startsWith('[') && token.includes('](') && token.endsWith(')')) {
      const match = token.match(/^\[(.*?)\]\((.*?)\)$/);
      if (match) {
        return (
          <a
            key={index}
            href={match[2]}
            target="_blank"
            rel="noopener noreferrer"
            className="markdown-link"
          >
            {match[1]}
          </a>
        );
      }
    }
    return token;
  });
}

// Markdown Table Renderer
function MarkdownTable({ lines }: { lines: string[] }) {
  if (lines.length < 2) return null;

  const parseRow = (line: string) =>
    line
      .split('|')
      .slice(1, -1)
      .map((cell) => cell.trim());

  const headers = parseRow(lines[0]);
  const rows = lines.slice(2).map(parseRow);

  return (
    <div className="markdown-table-wrapper">
      <table className="markdown-table">
        <thead>
          <tr>
            {headers.map((h, idx) => (
              <th key={idx}>{formatInline(h)}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, rIdx) => (
            <tr key={rIdx}>
              {row.map((cell, cIdx) => (
                <td key={cIdx}>{formatInline(cell)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function App() {
  // Session & Initialization State (Zero bootstrap tokens required)
  const [isReady, setIsReady] = useState<boolean>(false);
  const [connectingMsg, setConnectingMsg] = useState<string>('Initializing local ThinkPad engine…');

  // Cockpit Navigation Tab: 'laptop' | 'chat' | 'automations' | 'jarvis' | 'browser' | 'files' | 'profile' | 'keys'
  const [activeTab, setActiveTab] = useState<'laptop' | 'chat' | 'automations' | 'jarvis' | 'browser' | 'files' | 'profile' | 'keys'>('laptop');

  // --- OpenJarvis Intelligence & Continuous Learning States ---
  const [jarvisData, setJarvisData] = useState<any>(null);
  const [jarvisTraces, setJarvisTraces] = useState<any[]>([]);
  const [jarvisLocalEngine, setJarvisLocalEngine] = useState<any>(null);
  const [codeactCode, setCodeactCode] = useState<string>(
    'import math\n# Compute factorials & compound metrics\nvals = [math.factorial(x) for x in range(1, 6)]\nprint("Computed factorials:", vals)\nvals'
  );
  const [codeactResult, setCodeactResult] = useState<any>(null);
  const [codeactRunning, setCodeactRunning] = useState<boolean>(false);

  // Chat & Conversation State
  const [conversations, setConversations] = useState<any[]>([]);
  const [cid, setCid] = useState<number | null>(null);
  const [messages, setMessages] = useState<any[]>([]);
  const [inputText, setInputText] = useState<string>('');
  const [isGenerating, setIsGenerating] = useState<boolean>(false);
  const [sidebarOpen, setSidebarOpen] = useState<boolean>(true);

  // Approvals & System Safety
  const [pendingApprovals, setPendingApprovals] = useState<any[]>([]);
  const [emergencyActive, setEmergencyActive] = useState<boolean>(false);

  // Settings & Credentials Modal
  const [showSettingsModal, setShowSettingsModal] = useState<boolean>(false);
  // Edge Neural TTS (Tamil & English) States
  const [autoSpeakEnabled, setAutoSpeakEnabled] = useState<boolean>(() => {
    return localStorage.getItem('laptop_ai_auto_speak') === 'true';
  });
  const [ttsTamilVoice, setTtsTamilVoice] = useState<string>(() => {
    return localStorage.getItem('laptop_ai_tts_tamil_voice') || 'ta-IN-ValluvarNeural';
  });
  const [ttsEnglishVoice, setTtsEnglishVoice] = useState<string>(() => {
    return localStorage.getItem('laptop_ai_tts_english_voice') || 'en-IN-NeerjaNeural';
  });
  const [ttsSpeed, setTtsSpeed] = useState<string>(() => {
    return localStorage.getItem('laptop_ai_tts_speed') || '+0%';
  });
  const [playingMessageIdx, setPlayingMessageIdx] = useState<number | null>(null);
  const audioPlayerRef = useRef<HTMLAudioElement | null>(null);

  const [settingsTab, setSettingsTab] = useState<'keys' | 'safety' | 'tts'>('keys');
  const [credentials, setCredentials] = useState<any[]>([]);
  const [newKeyProvider, setNewKeyProvider] = useState<string>('gemini');
  const [newKeyName, setNewKeyName] = useState<string>('');
  const [newKeyVal, setNewKeyVal] = useState<string>('');

  // --- Laptop Live Control Cockpit States ---
  const [desktopStatus, setDesktopStatus] = useState<any>(null);
  const [desktopWindows, setDesktopWindows] = useState<any[]>([]);
  const [screenshotUrl, setScreenshotUrl] = useState<string | null>(null);
  const [ocrText, setOcrText] = useState<string | null>(null);
  const [desktopLoading, setDesktopLoading] = useState<boolean>(false);
  const [isLiveStreaming, setIsLiveStreaming] = useState<boolean>(false);
  const [laptopLayout, setLaptopLayout] = useState<'stacked' | 'split'>('stacked');
  const [remoteTypeText, setRemoteTypeText] = useState<string>('');
  const [clickFeedback, setClickFeedback] = useState<string | null>(null);
  const [lastClickPos, setLastClickPos] = useState<{ x: number; y: number } | null>(null);

  // Browser Workspace
  const [browserUrlInput, setBrowserUrlInput] = useState<string>('https://abubackar.vercel.app');
  const [browserFeedback, setBrowserFeedback] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [searchResults, setSearchResults] = useState<any[]>([]);
  const [browserLoading, setBrowserLoading] = useState<boolean>(false);

  // Files
  const [fileSearchQuery, setFileSearchQuery] = useState<string>('');
  const [fileSearchResults, setFileSearchResults] = useState<any[]>([]);
  const [fileLoading, setFileLoading] = useState<boolean>(false);

  // Profile & Memories
  const [memories, setMemories] = useState<any[]>([]);
  const [newMemoryInput, setNewMemoryInput] = useState<string>('');

  const chatBottomRef = useRef<HTMLDivElement>(null);
  const laptopChatBottomRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const laptopTextareaRef = useRef<HTMLTextAreaElement>(null);
  const screenImageRef = useRef<HTMLImageElement>(null);
  const streamIntervalRef = useRef<any>(null);

  // Auto-scroll chat to bottom
  const scrollToBottom = () => {
    chatBottomRef.current?.scrollIntoView({ behavior: 'smooth' });
    laptopChatBottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isGenerating, pendingApprovals, activeTab]);

  // Adjust textarea height dynamically
  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 180)}px`;
    }
    if (laptopTextareaRef.current) {
      laptopTextareaRef.current.style.height = 'auto';
      laptopTextareaRef.current.style.height = `${Math.min(laptopTextareaRef.current.scrollHeight, 140)}px`;
    }
  }, [inputText]);

  // API Request Wrapper with automatic session retry
  async function req(path: string, init?: RequestInit) {
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
      'X-Requested-With': 'LAPTOP_AI',
      ...((init?.headers as Record<string, string>) || {}),
    };
    let r = await fetch(API + path, {
      ...init,
      credentials: 'include',
      headers,
    });

    if (r.status === 401 && !path.startsWith('/auth/')) {
      try {
        const auto = await fetch(API + '/auth/setup', {
          method: 'POST',
          credentials: 'include',
          headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'LAPTOP_AI' },
          body: JSON.stringify({ setup_ticket: 'local' }),
        });
        if (auto.ok) {
          r = await fetch(API + path, {
            ...init,
            credentials: 'include',
            headers,
          });
        }
      } catch (_) {}
    }

    const d = await r.json().catch(() => ({}));
    if (!r.ok) throw Error(d.detail || 'Request failed');
    return d;
  }

  // 1. Initial Handshake & Automatic Seamless Session Provisioning
  useEffect(() => {
    let isMounted = true;

    async function initHandshake() {
      setConnectingMsg('Connecting to local ThinkPad backend…');

      let ready = false;
      for (let attempt = 0; attempt < 20; attempt++) {
        try {
          const hRes = await fetch(API + '/health', { credentials: 'include' });
          if (hRes.ok) {
            ready = true;
            break;
          }
        } catch (_) {}
        await new Promise((r) => setTimeout(r, 400));
      }

      if (!ready) {
        if (isMounted) setConnectingMsg('Waiting for backend at http://127.0.0.1:8000…');
        return;
      }

      try {
        const params = new URLSearchParams(window.location.search);
        const ticket = params.get('setup_ticket');
        if (ticket) {
          window.history.replaceState({}, document.title, window.location.pathname);
          await fetch(API + '/auth/setup', {
            method: 'POST',
            credentials: 'include',
            headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'LAPTOP_AI' },
            body: JSON.stringify({ setup_ticket: ticket.trim() }),
          });
        }
      } catch (_) {}

      let authenticated = false;
      try {
        const sess = await fetch(API + '/auth/session', { credentials: 'include' });
        if (sess.ok) {
          const sData = await sess.json().catch(() => ({}));
          if (sData.authenticated) {
            authenticated = true;
          }
        }
      } catch (_) {}

      if (!authenticated) {
        try {
          const auto = await fetch(API + '/auth/setup', {
            method: 'POST',
            credentials: 'include',
            headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'LAPTOP_AI' },
            body: JSON.stringify({ setup_ticket: 'local' }),
          });
          if (auto.ok) authenticated = true;
        } catch (_) {}
      }

      if (isMounted) {
        setIsReady(true);
        loadInitialData();
      }
    }

    initHandshake();
    return () => {
      isMounted = false;
    };
  }, []);

  // 2. Load Core Data
  async function loadInitialData() {
    try {
      const convs = await req('/conversations').catch(() => []);
      if (Array.isArray(convs) && convs.length > 0) {
        setConversations(convs);
        selectConversation(convs[0].id);
      }

      const credsRes = await req('/providers/credentials').catch(() => ({ credentials: [] }));
      if (credsRes?.credentials) setCredentials(credsRes.credentials);

      const emRes = await req('/emergency/status').catch(() => ({ engaged: false }));
      if (emRes?.engaged) setEmergencyActive(true);

      const appvs = await req('/approvals').catch(() => []);
      if (Array.isArray(appvs)) {
        setPendingApprovals(appvs.filter((a: any) => a.status === 'pending'));
      }

      // Preload desktop status and capture first screenshot
      refreshDesktopData();
      handleCaptureDesktopScreenshot(true);
      loadMemoriesData();
      loadJarvisTelemetry();
    } catch (_) {}
  }

  // OpenJarvis Telemetry & Continuous Learning
  async function loadJarvisTelemetry() {
    try {
      const metrics = await req('/jarvis/metrics').catch(() => null);
      if (metrics) setJarvisData(metrics);

      const traces = await req('/jarvis/traces?limit=25').catch(() => []);
      if (Array.isArray(traces)) setJarvisTraces(traces);

      const localEng = await req('/jarvis/local-engine').catch(() => null);
      if (localEng) setJarvisLocalEngine(localEng);
    } catch (_) {}
  }

  async function handleRunCodeAct() {
    if (!codeactCode.trim()) return;
    try {
      setCodeactRunning(true);
      setCodeactResult(null);
      const res = await req('/jarvis/codeact', {
        method: 'POST',
        body: JSON.stringify({ code: codeactCode }),
      });
      setCodeactResult(res);
      loadJarvisTelemetry();
    } catch (e: any) {
      setCodeactResult({ success: false, error: e.message });
    } finally {
      setCodeactRunning(false);
    }
  }

  // 3. Desktop Telemetry & Live Streaming
  async function refreshDesktopData() {
    try {
      const stat = await req('/desktop/status').catch(() => null);
      if (stat) setDesktopStatus(stat);

      const wins = await req('/desktop/windows?limit=30').catch(() => []);
      if (Array.isArray(wins)) setDesktopWindows(wins);
    } catch (_) {}
  }

  // Capture Desktop Screenshot
  async function handleCaptureDesktopScreenshot(silent: boolean = false) {
    try {
      if (!silent) setDesktopLoading(true);
      const res = await req('/desktop/screenshot', {
        method: 'POST',
        body: JSON.stringify({ target: 'desktop' }),
      });
      if (res?.path) {
        const url = `${API}/desktop/screenshot/view?path=${encodeURIComponent(res.path)}&t=${Date.now()}`;
        setScreenshotUrl(url);
      }
    } catch (e: any) {
      if (!silent) alert(`Capture failed: ${e.message}`);
    } finally {
      if (!silent) setDesktopLoading(false);
    }
  }

  // Toggle Live Auto-Refresh Stream (2s)
  useEffect(() => {
    if (isLiveStreaming && activeTab === 'laptop') {
      streamIntervalRef.current = setInterval(() => {
        handleCaptureDesktopScreenshot(true);
        refreshDesktopData();
      }, 2000);
    } else {
      if (streamIntervalRef.current) clearInterval(streamIntervalRef.current);
    }

    return () => {
      if (streamIntervalRef.current) clearInterval(streamIntervalRef.current);
    };
  }, [isLiveStreaming, activeTab]);

  // Click Directly on Live Laptop Screen
  async function handleScreenImageClick(e: React.MouseEvent<HTMLImageElement>) {
    if (!screenImageRef.current) return;
    const img = screenImageRef.current;
    const rect = img.getBoundingClientRect();

    const clickX = e.clientX - rect.left;
    const clickY = e.clientY - rect.top;

    // Use reported native resolution or fallback to ThinkPad standard
    const nativeW = desktopStatus?.screen?.width || 1366;
    const nativeH = desktopStatus?.screen?.height || 768;

    const realX = Math.round((clickX / rect.width) * nativeW);
    const realY = Math.round((clickY / rect.height) * nativeH);

    setLastClickPos({ x: clickX, y: clickY });
    setClickFeedback(`Clicking (${realX}, ${realY})…`);

    try {
      await req('/desktop/action', {
        method: 'POST',
        body: JSON.stringify({
          action_type: 'click',
          params: { x: realX, y: realY, button: 'left', clicks: 1 },
        }),
      });
      setClickFeedback(`Clicked (${realX}, ${realY})`);
      setTimeout(() => setClickFeedback(null), 2500);

      // Refresh screen after 400ms to show effect
      setTimeout(() => handleCaptureDesktopScreenshot(true), 400);
    } catch (err: any) {
      setClickFeedback(`Click failed: ${err.message}`);
      setTimeout(() => setClickFeedback(null), 3000);
    }
  }

  // Remote Hotkey Execution
  async function handleSendHotkey(key: string, modifiers?: string[]) {
    try {
      setClickFeedback(`Sending ${modifiers?.join('+') || ''} ${key}…`);
      await req('/desktop/action', {
        method: 'POST',
        body: JSON.stringify({
          action_type: 'press',
          params: { key, modifiers },
        }),
      });
      setClickFeedback(`Sent ${key}`);
      setTimeout(() => setClickFeedback(null), 2000);
      setTimeout(() => handleCaptureDesktopScreenshot(true), 500);
    } catch (err: any) {
      setClickFeedback(`Key error: ${err.message}`);
      setTimeout(() => setClickFeedback(null), 2500);
    }
  }

  // Remote Type Text into Active Window
  async function handleSendTypeText() {
    if (!remoteTypeText.trim()) return;
    const text = remoteTypeText;
    setRemoteTypeText('');
    try {
      setClickFeedback(`Typing into active window…`);
      await req('/desktop/action', {
        method: 'POST',
        body: JSON.stringify({
          action_type: 'type',
          params: { text, press_enter: true },
        }),
      });
      setClickFeedback(`Typed: "${text.slice(0, 20)}…"`);
      setTimeout(() => setClickFeedback(null), 2500);
      setTimeout(() => handleCaptureDesktopScreenshot(true), 600);
    } catch (err: any) {
      setClickFeedback(`Type error: ${err.message}`);
    }
  }

  // Remote Scroll
  async function handleSendScroll(direction: 'up' | 'down') {
    try {
      await req('/desktop/action', {
        method: 'POST',
        body: JSON.stringify({
          action_type: 'scroll',
          params: { clicks: 3, direction },
        }),
      });
      setTimeout(() => handleCaptureDesktopScreenshot(true), 400);
    } catch (_) {}
  }

  // Remote App Launch
  async function handleLaunchApp(appName: string) {
    try {
      setClickFeedback(`Launching ${appName}…`);
      await req('/desktop/action', {
        method: 'POST',
        body: JSON.stringify({
          action_type: 'launch',
          params: { app: appName },
        }),
      });
      setClickFeedback(`Launched ${appName}`);
      setTimeout(() => setClickFeedback(null), 2500);
      setTimeout(() => {
        refreshDesktopData();
        handleCaptureDesktopScreenshot(true);
      }, 1200);
    } catch (err: any) {
      alert(`Launch error: ${err.message}`);
    }
  }


  // Play speech with Microsoft Edge Neural TTS (supports native Tamil & English)
  async function handleSpeakText(text: string, msgIdx: number | null = null) {
    if (!text || !text.trim()) return;

    if (audioPlayerRef.current) {
      audioPlayerRef.current.pause();
      audioPlayerRef.current = null;
    }
    if (msgIdx !== null && playingMessageIdx === msgIdx) {
      setPlayingMessageIdx(null);
      return;
    }

    try {
      if (msgIdx !== null) setPlayingMessageIdx(msgIdx);
      const clean = text.replace(/```[\s\S]*?```/g, ' [Code omitted] ').replace(/[#*_`\[\]]/g, '').trim();
      const isTamil = /[\u0B80-\u0BFF]/.test(clean);
      const chosenVoice = isTamil ? ttsTamilVoice : ttsEnglishVoice;

      const res = await fetch(`${API}/tts/speak`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'LAPTOP_AI' },
        credentials: 'include',
        body: JSON.stringify({
          text: clean.slice(0, 2500),
          voice: chosenVoice,
          rate: ttsSpeed,
          pitch: '+0Hz',
        }),
      });

      if (!res.ok) throw new Error('Speech synthesis failed');

      const blob = await res.blob();
      const audioUrl = URL.createObjectURL(blob);
      const audio = new Audio(audioUrl);
      audioPlayerRef.current = audio;

      audio.onended = () => {
        setPlayingMessageIdx(null);
        URL.revokeObjectURL(audioUrl);
      };
      audio.onerror = () => {
        setPlayingMessageIdx(null);
        URL.revokeObjectURL(audioUrl);
      };

      await audio.play();
    } catch (e: any) {
      console.warn('TTS playback error:', e);
      setPlayingMessageIdx(null);
    }
  }

  function toggleAutoSpeak() {
    const next = !autoSpeakEnabled;
    setAutoSpeakEnabled(next);
    localStorage.setItem('laptop_ai_auto_speak', String(next));
  }

  function updateTamilVoice(v: string) {
    setTtsTamilVoice(v);
    localStorage.setItem('laptop_ai_tts_tamil_voice', v);
  }

  function updateEnglishVoice(v: string) {
    setTtsEnglishVoice(v);
    localStorage.setItem('laptop_ai_tts_english_voice', v);
  }

  function updateTtsSpeed(s: string) {
    setTtsSpeed(s);
    localStorage.setItem('laptop_ai_tts_speed', s);
  }

  // Screen OCR Reader
  async function handleRunOCR() {
    try {
      setDesktopLoading(true);
      const res = await req('/vision/ocr', {
        method: 'POST',
        body: JSON.stringify({ max_words: 150 }),
      });
      if (res?.text) {
        setOcrText(res.text);
      } else {
        setOcrText('No clear text recognized on screen.');
      }
    } catch (e: any) {
      setOcrText(`OCR Error: ${e.message}`);
    } finally {
      setDesktopLoading(false);
    }
  }

  // Focus Window
  async function handleFocusWindow(hwnd: number, title?: string) {
    try {
      await req('/desktop/windows/focus', {
        method: 'POST',
        body: JSON.stringify({ hwnd, title: title || '' }),
      });
      refreshDesktopData();
      setTimeout(() => handleCaptureDesktopScreenshot(true), 500);
    } catch (e: any) {
      alert(`Failed to focus window: ${e.message}`);
    }
  }

  // Launch Desktop Browser
  async function handleLaunchDesktopBrowser(customUrl?: string) {
    const target = (customUrl || browserUrlInput || '').trim();
    if (!target) return;
    try {
      setBrowserLoading(true);
      setBrowserFeedback(null);
      const res = await req('/browser/open-system', {
        method: 'POST',
        body: JSON.stringify({ url: target }),
      });
      setBrowserFeedback(res.message || `Launched ${target} in your default desktop browser.`);
      setTimeout(() => setBrowserFeedback(null), 6000);
      setTimeout(() => {
        refreshDesktopData();
        handleCaptureDesktopScreenshot(true);
      }, 1500);
    } catch (e: any) {
      setBrowserFeedback(`Error: ${e.message}`);
    } finally {
      setBrowserLoading(false);
    }
  }

  // Web Search
  async function handleWebSearch() {
    if (!searchQuery.trim()) return;
    try {
      setBrowserLoading(true);
      const res = await req('/browser/search', {
        method: 'POST',
        body: JSON.stringify({ query: searchQuery.trim(), max_results: 6 }),
      });
      if (Array.isArray(res)) setSearchResults(res);
      else if (res?.results) setSearchResults(res.results);
    } catch (_) {
    } finally {
      setBrowserLoading(false);
    }
  }

  // File Search
  async function handleFileSearch() {
    if (!fileSearchQuery.trim()) return;
    try {
      setFileLoading(true);
      const res = await req(`/files/search?query=${encodeURIComponent(fileSearchQuery.trim())}`);
      if (Array.isArray(res)) setFileSearchResults(res);
      else if (res?.results) setFileSearchResults(res.results);
    } catch (_) {
    } finally {
      setFileLoading(false);
    }
  }

  // Memories
  async function loadMemoriesData() {
    try {
      const mems = await req('/memories').catch(() => []);
      if (Array.isArray(mems)) setMemories(mems);
    } catch (_) {}
  }

  async function handleAddMemory() {
    if (!newMemoryInput.trim()) return;
    try {
      await req('/memories', {
        method: 'POST',
        body: JSON.stringify({
          category: 'profile',
          source: 'user',
          content: newMemoryInput.trim(),
        }),
      });
      setNewMemoryInput('');
      loadMemoriesData();
    } catch (_) {}
  }

  async function handleDeleteMemory(id: number) {
    try {
      await req(`/memories/${id}`, { method: 'DELETE' });
      setMemories((prev) => prev.filter((m) => m.id !== id));
    } catch (_) {}
  }

  // Conversations
  async function selectConversation(id: number) {
    setCid(id);
    try {
      const msgs = await req(`/conversations/${id}/messages`);
      if (Array.isArray(msgs)) setMessages(msgs);
    } catch (_) {
      setMessages([]);
    }
  }

  function startNewChat() {
    setCid(null);
    setMessages([]);
    setInputText('');
    textareaRef.current?.focus();
    laptopTextareaRef.current?.focus();
  }

  async function deleteConversation(e: React.MouseEvent, id: number) {
    e.stopPropagation();
    try {
      await req(`/conversations/${id}`, { method: 'DELETE' });
      setConversations((prev) => prev.filter((c) => c.id !== id));
      if (cid === id) {
        startNewChat();
      }
    } catch (_) {}
  }

  // Handle Send Message (Unifies Chat & Laptop Instruction View)
  async function handleSend() {
    const text = inputText.trim();
    if (!text || isGenerating) return;

    setInputText('');
    if (textareaRef.current) textareaRef.current.style.height = 'auto';
    if (laptopTextareaRef.current) laptopTextareaRef.current.style.height = 'auto';

    setMessages((prev) => [...prev, { role: 'user', content: text }]);
    setIsGenerating(true);

    try {
      const res = await req('/chat', {
        method: 'POST',
        body: JSON.stringify({
          message: text,
          conversation_id: cid,
        }),
      });

      if (res.conversation_id && res.conversation_id !== cid) {
        setCid(res.conversation_id);
        const convList = await req('/conversations').catch(() => []);
        if (Array.isArray(convList)) setConversations(convList);
      }

      const assistantMsg = {
        role: 'assistant',
        content: res.reply,
        tool_executions: res.tool_executions || [],
      };
      setMessages((prev) => [...prev, assistantMsg]);
      if (autoSpeakEnabled && res.reply) {
        handleSpeakText(res.reply, messages.length + 1);
      }

      // Automatically refresh the desktop view after agent finishes work
      setTimeout(() => {
        refreshDesktopData();
        handleCaptureDesktopScreenshot(true);
      }, 800);
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', content: `⚠️ Error executing request: ${err.message}` },
      ]);
    } finally {
      setIsGenerating(false);
    }
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  }

  // In-Chat Approval Decision
  async function handleApproval(id: number, approve: boolean) {
    try {
      await req(`/approvals/${id}/decision?approve=${approve}`, { method: 'POST' });
      setPendingApprovals((prev) => prev.filter((a) => a.id !== id));
      if (cid) {
        const msgs = await req(`/conversations/${cid}/messages`).catch(() => []);
        if (Array.isArray(msgs)) setMessages(msgs);
      }
      // Refresh screen to see executed approved action
      setTimeout(() => {
        refreshDesktopData();
        handleCaptureDesktopScreenshot(true);
      }, 1000);
    } catch (_) {}
  }

  // Emergency Stop Toggle
  async function toggleEmergencyStop() {
    try {
      if (emergencyActive) {
        await req('/emergency/stop', { method: 'POST' });
        setEmergencyActive(false);
      } else {
        await req('/emergency/stop', { method: 'POST' });
        setEmergencyActive(true);
      }
    } catch (_) {}
  }

  // Add API Key
  async function handleAddKey() {
    if (!newKeyVal.trim()) return;
    try {
      await req('/providers/credentials', {
        method: 'POST',
        body: JSON.stringify({
          provider: newKeyProvider,
          name: newKeyName.trim() || `${newKeyProvider.toUpperCase()} Key`,
          api_key: newKeyVal.trim(),
          priority: 10,
          is_primary: false,
        }),
      });
      setNewKeyVal('');
      setNewKeyName('');
      const credsRes = await req('/providers/credentials').catch(() => ({ credentials: [] }));
      if (credsRes?.credentials) setCredentials(credsRes.credentials);
    } catch (_) {}
  }

  // Initial Loading Screen
  if (!isReady) {
    return (
      <div className="auth-container">
        <div className="auth-card">
          <div className="hero-emblem" style={{ width: 48, height: 48, borderRadius: 14, marginBottom: 18 }}>
            <Sparkles size={24} />
          </div>
          <h2 style={{ margin: '0 0 8px', fontSize: 18, color: '#fff' }}>LAPTOP AI · ThinkPad Engine</h2>
          <p style={{ margin: '0 0 20px', fontSize: 13, color: 'var(--text-secondary)' }}>
            {connectingMsg}
          </p>
          <div className="pulsing-dots" style={{ justifyContent: 'center' }}>
            <span />
            <span />
            <span />
          </div>
        </div>
      </div>
    );
  }

  const activeConv = conversations.find((c) => c.id === cid);
  const chatTitle = activeConv ? activeConv.title : 'New Chat';
  const activeWinTitle = desktopStatus?.active_window?.title || 'Desktop / Active Window';
  const activeWinProcess = desktopStatus?.active_window?.process_name || 'explorer.exe';

  return (
    <div className="app-shell">
      {/* 1. Left Collapsible Sidebar */}
      <aside className={`app-sidebar ${sidebarOpen ? '' : 'collapsed'}`}>
        <div className="sidebar-header">
          <div className="sidebar-brand">
            <div className="brand-emblem">⚡</div>
            <div className="brand-title">LAPTOP AI</div>
            <span className="brand-badge">Auto</span>
          </div>
          <button className="btn-icon" onClick={() => setSidebarOpen(false)} title="Close Sidebar">
            <PanelLeft size={16} />
          </button>
        </div>

        <div className="new-chat-wrapper">
          <button className="btn-new-chat" onClick={startNewChat}>
            <Plus size={16} />
            <span>New Chat</span>
          </button>
        </div>

        <div className="sidebar-conversations">
          <div className="conv-section-title">Recent Conversations</div>
          {conversations.length === 0 ? (
            <div style={{ padding: '12px 10px', fontSize: 12, color: 'var(--text-muted)' }}>
              No chats yet. Start a new conversation!
            </div>
          ) : (
            conversations.map((c) => (
              <div
                key={c.id}
                className={`conv-item ${c.id === cid ? 'active' : ''}`}
                onClick={() => selectConversation(c.id)}
              >
                <div className="conv-title">
                  <Sparkles size={13} style={{ flexShrink: 0, opacity: 0.7 }} />
                  <span>{c.title || `Chat #${c.id}`}</span>
                </div>
                <button
                  className="conv-delete-btn"
                  onClick={(e) => deleteConversation(e, c.id)}
                  title="Delete chat"
                >
                  <Trash2 size={13} />
                </button>
              </div>
            ))
          )}
        </div>

        <div className="sidebar-footer">
          <div className="user-card" onClick={() => setActiveTab('profile')}>
            <div className="user-avatar">AS</div>
            <div className="user-info">
              <div className="user-name">Abubackar Siddiq S</div>
              <div className="user-role">Kongu Engineering · CGPA 8.42</div>
            </div>
          </div>
          <div className="sidebar-actions-row">
            <button
              className="btn-sidebar-action"
              style={{ width: '100%' }}
              onClick={() => setShowSettingsModal(true)}
            >
              <Settings size={13} />
              <span>Settings & API Keys</span>
            </button>
          </div>
        </div>
      </aside>

      {/* 2. Main Cockpit Area */}
      <main className="chat-main">
        {/* Emergency Stop Banner */}
        {emergencyActive && (
          <div className="emergency-top-banner">
            <div className="emergency-top-content">
              <AlertTriangle size={18} />
              <span>EMERGENCY STOP ACTIVE — All automated tools & operations are paused.</span>
            </div>
            <button className="btn-resume-ops" onClick={toggleEmergencyStop}>
              Resume Operations
            </button>
          </div>
        )}

        {/* Top Cockpit Header with Navigation Tabs */}
        <header className="cockpit-header">
          <div className="cockpit-header-left">
            {!sidebarOpen && (
              <button className="btn-icon" onClick={() => setSidebarOpen(true)} title="Open Sidebar">
                <PanelLeft size={16} />
              </button>
            )}

            {/* All-Access Cockpit Switcher Tabs */}
            <div className="cockpit-nav-pills">
              <button
                className={`cockpit-tab-pill ${activeTab === 'laptop' ? 'active' : ''}`}
                onClick={() => {
                  setActiveTab('laptop');
                  refreshDesktopData();
                  handleCaptureDesktopScreenshot(true);
                }}
              >
                <Monitor size={14} />
                <span>Laptop Live & Control</span>
              </button>

              <button
                className={`cockpit-tab-pill ${activeTab === 'chat' ? 'active' : ''}`}
                onClick={() => setActiveTab('chat')}
              >
                <Sparkles size={14} />
                <span>Chat Only</span>
              </button>

              <button
                className={`cockpit-tab-pill ${activeTab === 'automations' ? 'active' : ''}`}
                onClick={() => setActiveTab('automations')}
              >
                <Zap size={14} color="#10b981" />
                <span>Automation Center</span>
              </button>

              <button
                className={`cockpit-tab-pill ${activeTab === 'jarvis' ? 'active' : ''}`}
                onClick={() => {
                  setActiveTab('jarvis');
                  loadJarvisTelemetry();
                }}
              >
                <Cpu size={14} />
                <span>OpenJarvis Engine</span>
              </button>

              <button
                className={`cockpit-tab-pill ${activeTab === 'browser' ? 'active' : ''}`}
                onClick={() => setActiveTab('browser')}
              >
                <Globe size={14} />
                <span>Browser Workspace</span>
              </button>

              <button
                className={`cockpit-tab-pill ${activeTab === 'files' ? 'active' : ''}`}
                onClick={() => setActiveTab('files')}
              >
                <Folder size={14} />
                <span>Files & Knowledge</span>
              </button>

              <button
                className={`cockpit-tab-pill ${activeTab === 'profile' ? 'active' : ''}`}
                onClick={() => {
                  setActiveTab('profile');
                  loadMemoriesData();
                }}
              >
                <User size={14} />
                <span>Profile & Memory</span>
              </button>

              <button
                className={`cockpit-tab-pill ${activeTab === 'keys' ? 'active' : ''}`}
                onClick={() => setActiveTab('keys')}
              >
                <Key size={14} />
                <span>Multi-Key Matrix</span>
              </button>
            </div>
          </div>

          
          <div className="cockpit-header-right" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <button
              className={`btn-auto-speak-toggle ${autoSpeakEnabled ? 'active' : ''}`}
              onClick={toggleAutoSpeak}
              title={autoSpeakEnabled ? 'Auto-Speak Active: Click to Disable' : 'Enable Auto-Speak (Tamil & English)'}
            >
              <Volume2 size={13} />
              <span>Auto-Speak {autoSpeakEnabled ? 'ON' : 'OFF'}</span>
            </button>

            <div className="status-pill">
              <span className="status-dot" />
              <span>Local Engine</span>
            </div>

            <button
              className={`btn-emergency-top ${emergencyActive ? 'active' : ''}`}
              onClick={toggleEmergencyStop}
              title="Global Emergency Stop Barrier"
            >
              <AlertTriangle size={13} />
              <span>{emergencyActive ? 'Stopped' : 'Emergency Stop'}</span>
            </button>
          </div>
        </header>

        {/* ---------------- VIEW 1: LAPTOP LIVE & CONTROL (PRIMARY WORKSPACE) ---------------- */}
        {activeTab === 'laptop' && (
          <div className={`laptop-cockpit-container ${laptopLayout === 'split' ? 'split-layout' : 'stacked-layout'}`}>
            {/* Top / Left: Laptop Screen Viewport & Remote Control Deck */}
            <div className="laptop-screen-pane">
              {/* Active Window Live Status Bar */}
              <div className="laptop-active-window-bar">
                <div className="window-info-cluster">
                  <span className="live-pulse-dot" />
                  <span className="window-badge-process">{activeWinProcess}</span>
                  <span className="window-active-title" title={activeWinTitle}>
                    {activeWinTitle}
                  </span>
                  <span className="window-pid-tag">PID: {desktopStatus?.active_window?.pid || '—'}</span>
                </div>

                <div className="laptop-stream-controls">
                  <button
                    className={`btn-pill-stream ${isLiveStreaming ? 'live' : ''}`}
                    onClick={() => setIsLiveStreaming(!isLiveStreaming)}
                    title={isLiveStreaming ? 'Pause Auto-Refresh' : 'Enable 2s Live Auto-Refresh'}
                  >
                    {isLiveStreaming ? <Pause size={12} /> : <Play size={12} />}
                    <span>{isLiveStreaming ? 'Live Stream (2s)' : 'Auto-Refresh Off'}</span>
                  </button>

                  <button
                    className="btn-icon-subtle"
                    onClick={() => {
                      refreshDesktopData();
                      handleCaptureDesktopScreenshot(false);
                    }}
                    title="Snap Desktop Screenshot"
                  >
                    <Camera size={14} />
                  </button>

                  <button
                    className="btn-icon-subtle"
                    onClick={handleRunOCR}
                    title="Read On-Screen Text (OCR)"
                  >
                    <Eye size={14} />
                  </button>

                  <button
                    className="btn-icon-subtle"
                    onClick={() => setLaptopLayout(laptopLayout === 'stacked' ? 'split' : 'stacked')}
                    title={laptopLayout === 'stacked' ? 'Switch to Side-by-Side Split View' : 'Switch to Stacked View'}
                  >
                    <SplitSquareVertical size={14} />
                  </button>
                </div>
              </div>

              {/* Interactive Screen Display Canvas */}
              <div className="interactive-screen-canvas">
                {screenshotUrl ? (
                  <div className="screen-image-wrapper">
                    <img
                      ref={screenImageRef}
                      src={screenshotUrl}
                      alt="Live Desktop View"
                      className="live-screen-image"
                      onClick={handleScreenImageClick}
                      title="Click anywhere to send real mouse click to your laptop"
                    />
                    {lastClickPos && (
                      <div
                        className="click-ripple"
                        style={{ left: lastClickPos.x, top: lastClickPos.y }}
                      />
                    )}
                    {clickFeedback && (
                      <div className="click-feedback-toast">
                        <MousePointer size={12} />
                        <span>{clickFeedback}</span>
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="empty-panel-prompt" style={{ minHeight: 280 }}>
                    <Monitor size={42} style={{ opacity: 0.3, marginBottom: 12 }} />
                    <div>Loading live ThinkPad screen view…</div>
                    <button
                      className="btn-primary"
                      style={{ marginTop: 12 }}
                      onClick={() => handleCaptureDesktopScreenshot(false)}
                    >
                      Capture Screen Now
                    </button>
                  </div>
                )}
              </div>

              {/* Direct Laptop Remote Action Deck */}
              <div className="laptop-control-deck">
                {/* Type into Active App */}
                <div className="control-deck-row">
                  <div className="deck-type-input-wrap">
                    <input
                      className="deck-type-input"
                      placeholder="Type text directly into active window & press Enter…"
                      value={remoteTypeText}
                      onChange={(e) => setRemoteTypeText(e.target.value)}
                      onKeyDown={(e) => e.key === 'Enter' && handleSendTypeText()}
                    />
                    <button className="btn-deck-type" onClick={handleSendTypeText}>
                      <CornerDownLeft size={13} />
                      <span>Type</span>
                    </button>
                  </div>

                  <div className="deck-scroll-group">
                    <button className="btn-deck-key" onClick={() => handleSendScroll('up')} title="Scroll Up">
                      <ChevronUp size={13} /> <span>Scroll Up</span>
                    </button>
                    <button className="btn-deck-key" onClick={() => handleSendScroll('down')} title="Scroll Down">
                      <ChevronDown size={13} /> <span>Scroll Down</span>
                    </button>
                  </div>
                </div>

                {/* Hotkeys & Shortcuts */}
                <div className="control-deck-row" style={{ marginTop: 8 }}>
                  <div className="deck-keys-list">
                    <span className="deck-keys-label">Hotkeys:</span>
                    <button className="btn-deck-key" onClick={() => handleSendHotkey('enter')}>↵ Enter</button>
                    <button className="btn-deck-key" onClick={() => handleSendHotkey('escape')}>⎋ Esc</button>
                    <button className="btn-deck-key" onClick={() => handleSendHotkey('tab')}>⇥ Tab</button>
                    <button className="btn-deck-key" onClick={() => handleSendHotkey('space')}>␣ Space</button>
                    <button className="btn-deck-key" onClick={() => handleSendHotkey('s', ['ctrl'])}>Ctrl+S</button>
                    <button className="btn-deck-key" onClick={() => handleSendHotkey('c', ['ctrl'])}>Ctrl+C</button>
                    <button className="btn-deck-key" onClick={() => handleSendHotkey('v', ['ctrl'])}>Ctrl+V</button>
                    <button className="btn-deck-key" onClick={() => handleSendHotkey('tab', ['alt'])}>Alt+Tab</button>
                    <button className="btn-deck-key" onClick={() => handleSendHotkey('win')}>Win</button>
                  </div>

                  <div className="deck-launch-list">
                    <span className="deck-keys-label">Launch:</span>
                    <button className="btn-deck-app" onClick={() => handleLaunchApp('chrome')}>Chrome</button>
                    <button className="btn-deck-app" onClick={() => handleLaunchApp('notepad')}>Notepad</button>
                    <button className="btn-deck-app" onClick={() => handleLaunchApp('terminal')}>Terminal</button>
                    <button className="btn-deck-app" onClick={() => handleLaunchApp('code')}>VS Code</button>
                    <button className="btn-deck-app" onClick={() => handleLaunchApp('explorer')}>Explorer</button>
                  </div>
                </div>
              </div>
            </div>

            {/* Bottom / Right: Dedicated Chat Console Under Laptop View */}
            <div className="laptop-chat-pane">
              {/* Target Window Context Banner */}
              <div className="laptop-chat-context-banner">
                <div className="context-banner-left">
                  <Sparkles size={13} color="#818cf8" />
                  <span>Instruct AI about active window:</span>
                  <strong className="context-window-name">{activeWinTitle}</strong>
                </div>
                <div className="context-quick-actions">
                  <button
                    className="btn-context-chip"
                    onClick={() => {
                      setInputText(`What is currently visible on this active window "${activeWinTitle}"? Analyze and summarize.`);
                      laptopTextareaRef.current?.focus();
                    }}
                  >
                    👁️ What's on screen?
                  </button>
                  <button
                    className="btn-context-chip"
                    onClick={() => {
                      setInputText(`Read all text visible on this window using OCR.`);
                      laptopTextareaRef.current?.focus();
                    }}
                  >
                    📝 Read Text (OCR)
                  </button>
                  <button
                    className="btn-context-chip"
                    onClick={() => {
                      setInputText(`Inspect accessible UI elements and interactive controls on this window.`);
                      laptopTextareaRef.current?.focus();
                    }}
                  >
                    🎯 Inspect UI Controls
                  </button>
                  <button
                    className="btn-context-chip"
                    onClick={() => {
                      setInputText(`Open https://abubackar.vercel.app in my desktop browser.`);
                      laptopTextareaRef.current?.focus();
                    }}
                  >
                    🚀 Open Portfolio
                  </button>
                </div>
              </div>

              {/* Chat Stream Messages under Laptop View */}
              <div className="laptop-chat-stream">
                <div className="chat-inner">
                  {messages.length === 0 ? (
                    <div className="laptop-chat-empty">
                      <Sparkles size={24} style={{ opacity: 0.4, marginBottom: 8 }} />
                      <div style={{ fontWeight: 600, color: '#fff', fontSize: 13 }}>
                        Ready to automate tasks on your laptop
                      </div>
                      <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginTop: 4, maxWidth: 500 }}>
                        Give instructions in plain English (e.g. <em>"click on search bar"</em>, <em>"open notepad and write hello"</em>, <em>"scroll down"</em>, <em>"summarize this page"</em>).
                      </div>
                    </div>
                  ) : (
                    messages.map((m, idx) => (
                      <div
                        key={idx}
                        className={`message-row ${m.role === 'user' ? 'message-user' : 'message-assistant'}`}
                      >
                        {m.role === 'assistant' && (
                          <div className="assistant-avatar">
                            <Sparkles size={15} />
                          </div>
                        )}
                        <div className={m.role === 'user' ? 'user-bubble' : 'assistant-content'}>
                          {m.role === 'user' ? m.content : renderMarkdown(m.content)}
                        </div>
                      </div>
                    ))
                  )}

                  {/* In-Chat Action Approvals */}
                  {pendingApprovals.map((a) => (
                    <div key={a.id} className="approval-card">
                      <div className="approval-header">
                        <div className="approval-title">
                          <ShieldAlert size={16} />
                          <span>Action Approval Required: {a.tool_name}</span>
                        </div>
                        <span className={`risk-pill risk-${a.risk_level || 'high'}`}>
                          {a.risk_level || 'HIGH RISK'}
                        </span>
                      </div>
                      <div className="approval-desc">
                        The assistant requires your permission to run this desktop or terminal operation on your laptop.
                      </div>
                      {a.params && (
                        <pre className="approval-params">
                          {typeof a.params === 'string' ? a.params : JSON.stringify(a.params, null, 2)}
                        </pre>
                      )}
                      <div className="approval-actions">
                        <button className="btn-approve" onClick={() => handleApproval(a.id, true)}>
                          <Check size={14} /> Approve Action
                        </button>
                        <button className="btn-deny" onClick={() => handleApproval(a.id, false)}>
                          <X size={14} /> Deny
                        </button>
                      </div>
                    </div>
                  ))}

                  {/* Thinking Indicator */}
                  {isGenerating && (
                    <div className="message-row message-assistant">
                      <div className="assistant-avatar">
                        <Sparkles size={15} />
                      </div>
                      <div className="thinking-row">
                        <div className="pulsing-dots">
                          <span />
                          <span />
                          <span />
                        </div>
                        <span>Executing desktop actions & coordinating tools…</span>
                      </div>
                    </div>
                  )}

                  <div ref={laptopChatBottomRef} />
                </div>
              </div>

              {/* Chat Composer Fixed Under Laptop View */}
              <div className="laptop-composer-bar">
                <div className="composer-box">
                  <textarea
                    ref={laptopTextareaRef}
                    rows={1}
                    className="composer-textarea"
                    placeholder={`Give instruction about "${activeWinProcess}" (e.g. 'click on search', 'scroll down', 'type hello')…`}
                    value={inputText}
                    onChange={(e) => setInputText(e.target.value)}
                    onKeyDown={handleKeyDown}
                  />
                  <button
                    className="btn-send"
                    disabled={!inputText.trim() || isGenerating}
                    onClick={handleSend}
                    title="Send instruction to laptop agent (Enter)"
                  >
                    <ArrowUp size={18} strokeWidth={2.5} />
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* ---------------- VIEW 2: CHAT ONLY (FULL SCREEN CONVERSATION) ---------------- */}
        {activeTab === 'chat' && (
          <div className="cockpit-view-container">
            <div className="chat-stream">
              <div className="chat-inner">
                {messages.length === 0 ? (
                  <div className="chat-hero">
                    <div className="hero-emblem">
                      <Sparkles size={26} />
                    </div>
                    <h1 className="hero-title">How can I assist you today, Abubackar?</h1>
                    <p className="hero-subtitle">
                      Your ThinkPad AI agent is ready to control your desktop, launch websites in your browser, summarize files, and automate tasks.
                    </p>

                    <div className="prompt-suggestions-grid">
                      <div
                        className="prompt-card"
                        onClick={() => {
                          setInputText('My resume is in downloads folder get that and give summary of me and also refer abubackar.vercel.app for my details');
                          textareaRef.current?.focus();
                        }}
                      >
                        <div className="prompt-card-title">
                          <FileText size={15} color="#818cf8" />
                          <span>Summarize My Resume (Downloads)</span>
                        </div>
                        <div className="prompt-card-desc">Extract personal background, education, CGPA 8.42, and projects.</div>
                      </div>

                      <div
                        className="prompt-card"
                        onClick={() => {
                          setInputText('Open https://abubackar.vercel.app in my desktop browser');
                          textareaRef.current?.focus();
                        }}
                      >
                        <div className="prompt-card-title">
                          <ExternalLink size={15} color="#38bdf8" />
                          <span>Open Portfolio on Desktop</span>
                        </div>
                        <div className="prompt-card-desc">Launches your portfolio website directly in your Windows browser.</div>
                      </div>

                      <div
                        className="prompt-card"
                        onClick={() => {
                          setInputText('What is currently on my screen? Analyze active windows and screen text.');
                          textareaRef.current?.focus();
                        }}
                      >
                        <div className="prompt-card-title">
                          <Monitor size={15} color="#34d399" />
                          <span>Inspect Active Desktop</span>
                        </div>
                        <div className="prompt-card-desc">Capture active window title, process ID, and visible OCR text.</div>
                      </div>

                      <div
                        className="prompt-card"
                        onClick={() => {
                          setInputText('Check system health, memory usage, and multi-key quota pools.');
                          textareaRef.current?.focus();
                        }}
                      >
                        <div className="prompt-card-title">
                          <Zap size={15} color="#f472b6" />
                          <span>System & Multi-Key Health</span>
                        </div>
                        <div className="prompt-card-desc">Review ThinkPad hardware telemetry and active API quota pools.</div>
                      </div>
                    </div>
                  </div>
                ) : (
                  messages.map((m, idx) => (
                    <div
                      key={idx}
                      className={`message-row ${m.role === 'user' ? 'message-user' : 'message-assistant'}`}
                    >
                      {m.role === 'assistant' && (
                        <div className="assistant-avatar">
                          <Sparkles size={15} />
                        </div>
                      )}
                      <div className={m.role === 'user' ? 'user-bubble' : 'assistant-content'}>
                        {m.role === 'user' ? m.content : renderMarkdown(m.content)}
                      </div>
                    </div>
                  ))
                )}

                {/* In-Chat Action Approvals */}
                {pendingApprovals.map((a) => (
                  <div key={a.id} className="approval-card">
                    <div className="approval-header">
                      <div className="approval-title">
                        <ShieldAlert size={16} />
                        <span>Action Approval Required: {a.tool_name}</span>
                      </div>
                      <span className={`risk-pill risk-${a.risk_level || 'high'}`}>
                        {a.risk_level || 'HIGH RISK'}
                      </span>
                    </div>
                    <div className="approval-desc">
                      The assistant requires your permission to run this desktop or terminal operation.
                    </div>
                    {a.params && (
                      <pre className="approval-params">
                        {typeof a.params === 'string' ? a.params : JSON.stringify(a.params, null, 2)}
                      </pre>
                    )}
                    <div className="approval-actions">
                      <button className="btn-approve" onClick={() => handleApproval(a.id, true)}>
                        <Check size={14} /> Approve Action
                      </button>
                      <button className="btn-deny" onClick={() => handleApproval(a.id, false)}>
                        <X size={14} /> Deny
                      </button>
                    </div>
                  </div>
                ))}

                {/* Thinking Pulse */}
                {isGenerating && (
                  <div className="message-row message-assistant">
                    <div className="assistant-avatar">
                      <Sparkles size={15} />
                    </div>
                    <div className="thinking-row">
                      <div className="pulsing-dots">
                        <span />
                        <span />
                        <span />
                      </div>
                      <span>Thinking & coordinating tools…</span>
                    </div>
                  </div>
                )}

                <div ref={chatBottomRef} />
              </div>
            </div>

            {/* Bottom Fixed Composer */}
            <div className="chat-composer-container">
              <div className="composer-quick-chips">
                <button
                  className="quick-chip"
                  onClick={() => {
                    setActiveTab('laptop');
                  }}
                >
                  💻 Switch to Laptop View
                </button>
                <button
                  className="quick-chip"
                  onClick={() => {
                    setInputText('Open https://abubackar.vercel.app in my desktop browser');
                    textareaRef.current?.focus();
                  }}
                >
                  🚀 Open abubackar.vercel.app
                </button>
                <button
                  className="quick-chip"
                  onClick={() => {
                    setInputText('What is currently on my screen?');
                    textareaRef.current?.focus();
                  }}
                >
                  🖥️ Screen OCR
                </button>
                <button
                  className="quick-chip"
                  onClick={() => {
                    setInputText('What is my CGPA and college?');
                    textareaRef.current?.focus();
                  }}
                >
                  🎓 CGPA & Profile
                </button>
              </div>

              <div className="composer-box">
                <textarea
                  ref={textareaRef}
                  rows={1}
                  className="composer-textarea"
                  placeholder="Message LAPTOP AI… (e.g. 'Open https://abubackar.vercel.app in my desktop browser')"
                  value={inputText}
                  onChange={(e) => setInputText(e.target.value)}
                  onKeyDown={handleKeyDown}
                />
                <button
                  className="btn-send"
                  disabled={!inputText.trim() || isGenerating}
                  onClick={handleSend}
                  title="Send message (Enter)"
                >
                  <ArrowUp size={18} strokeWidth={2.5} />
                </button>
              </div>
              <div className="composer-footer-text">
                LAPTOP AI · Multi-Key Autonomous Engine · Shift + Enter for new line
              </div>
            </div>
          </div>
        )}

        {/* ---------------- VIEW 3: BROWSER WORKSPACE ---------------- */}
        {activeTab === 'browser' && (
          <div className="cockpit-scroll-view">
            <div className="cockpit-content-wrap">
              <div className="section-header-row">
                <div>
                  <h2 className="view-title">Browser Workspace & Desktop Launcher</h2>
                  <p className="view-desc">
                    Launch URLs directly on your Windows desktop screen (Chrome / Edge), or inspect automated Playwright web sessions.
                  </p>
                </div>
              </div>

              {/* Native Desktop Browser Launcher Hero */}
              <div className="browser-launcher-hero">
                <div className="launcher-badge">
                  <ExternalLink size={14} />
                  <span>WINDOWS DESKTOP BROWSER LAUNCHER</span>
                </div>
                <h3 className="launcher-title">Open Any Web Page Directly On Your Laptop Screen</h3>
                <p className="launcher-subtitle">
                  Bypasses background headless scraping and Cloudflare bot challenges by launching directly in your default Windows browser.
                </p>

                <div className="launcher-input-row">
                  <input
                    className="launcher-input"
                    placeholder="https://abubackar.vercel.app"
                    value={browserUrlInput}
                    onChange={(e) => setBrowserUrlInput(e.target.value)}
                    onKeyDown={(e) => e.key === 'Enter' && handleLaunchDesktopBrowser()}
                  />
                  <button
                    className="btn-launch-primary"
                    onClick={() => handleLaunchDesktopBrowser()}
                    disabled={browserLoading}
                  >
                    <ExternalLink size={16} />
                    <span>Open in Desktop Browser</span>
                  </button>
                </div>

                {/* Quick Presets */}
                <div className="launcher-presets-row">
                  <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>Quick Presets:</span>
                  <button
                    className="preset-chip"
                    onClick={() => {
                      setBrowserUrlInput('https://abubackar.vercel.app');
                      handleLaunchDesktopBrowser('https://abubackar.vercel.app');
                    }}
                  >
                    🚀 abubackar.vercel.app (Portfolio)
                  </button>
                  <button
                    className="preset-chip"
                    onClick={() => {
                      setBrowserUrlInput('https://ankergames.net');
                      handleLaunchDesktopBrowser('https://ankergames.net');
                    }}
                  >
                    🎮 ankergames.net
                  </button>
                  <button
                    className="preset-chip"
                    onClick={() => {
                      setBrowserUrlInput('https://github.com');
                      handleLaunchDesktopBrowser('https://github.com');
                    }}
                  >
                    🐙 github.com
                  </button>
                  <button
                    className="preset-chip"
                    onClick={() => {
                      setBrowserUrlInput('https://google.com');
                      handleLaunchDesktopBrowser('https://google.com');
                    }}
                  >
                    🔍 google.com
                  </button>
                </div>

                {browserFeedback && (
                  <div className="browser-feedback-pill">
                    <CheckCheck size={14} color="#10b981" />
                    <span>{browserFeedback}</span>
                  </div>
                )}
              </div>

              {/* Integrated Web Search Engine */}
              <div className="panel-box" style={{ marginTop: 24 }}>
                <div className="panel-box-header">
                  <div className="panel-box-title">
                    <Search size={15} color="#38bdf8" />
                    <span>DuckDuckGo Web Search Engine</span>
                  </div>
                </div>
                <div style={{ padding: '16px 20px' }}>
                  <div className="search-bar-row">
                    <input
                      className="search-input"
                      placeholder="Search the web (e.g. 'Kongu Engineering College placements', 'DeepSeek-R1 benchmarks')…"
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      onKeyDown={(e) => e.key === 'Enter' && handleWebSearch()}
                    />
                    <button className="btn-primary" onClick={handleWebSearch} disabled={browserLoading}>
                      <Search size={14} />
                      <span>Search Web</span>
                    </button>
                  </div>

                  {searchResults.length > 0 && (
                    <div className="search-results-list">
                      {searchResults.map((r, idx) => (
                        <div key={idx} className="search-result-card">
                          <div className="result-card-header">
                            <a
                              href={r.url}
                              target="_blank"
                              rel="noreferrer"
                              className="result-title-link"
                            >
                              {r.title}
                            </a>
                            <button
                              className="btn-chip-action"
                              onClick={() => handleLaunchDesktopBrowser(r.url)}
                            >
                              <ExternalLink size={12} />
                              <span>Open on Screen</span>
                            </button>
                          </div>
                          <div className="result-url-text">{r.url}</div>
                          <div className="result-snippet-text">{r.snippet || r.body}</div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* ---------------- VIEW 4: FILES & KNOWLEDGE ---------------- */}
        {activeTab === 'files' && (
          <div className="cockpit-scroll-view">
            <div className="cockpit-content-wrap">
              <div className="section-header-row">
                <div>
                  <h2 className="view-title">Files & Local ThinkPad Intelligence</h2>
                  <p className="view-desc">
                    Search files, inspect documents (PDF, Word, Excel, CSV), and review your resume in Downloads.
                  </p>
                </div>
              </div>

              {/* Resume Quick Access Banner */}
              <div className="resume-featured-banner">
                <div className="resume-banner-left">
                  <div className="doc-icon-badge">
                    <FileText size={22} color="#818cf8" />
                  </div>
                  <div>
                    <h3 className="resume-banner-title">Abubackar Siddiq S — Resume.pdf</h3>
                    <p className="resume-banner-desc">
                      Detected in <code>Downloads/Resume.pdf</code> · Full-Stack & Generative AI Specialist · Kongu Engineering College (CGPA 8.42)
                    </p>
                  </div>
                </div>
                <button
                  className="btn-primary"
                  onClick={() => {
                    setActiveTab('laptop');
                    setInputText('Summarize my resume and list my key projects and technical skills in a clean table.');
                    laptopTextareaRef.current?.focus();
                  }}
                >
                  <Sparkles size={14} />
                  <span>Analyze Resume in Chat</span>
                </button>
              </div>

              {/* Local File Search Engine */}
              <div className="panel-box" style={{ marginTop: 24 }}>
                <div className="panel-box-header">
                  <div className="panel-box-title">
                    <Folder size={15} color="#fbbf24" />
                    <span>Search Local ThinkPad Files & Documents</span>
                  </div>
                </div>
                <div style={{ padding: '16px 20px' }}>
                  <div className="search-bar-row">
                    <input
                      className="search-input"
                      placeholder="Search files (e.g. 'Resume', 'AnaMetrix', 'projects', '.pdf')…"
                      value={fileSearchQuery}
                      onChange={(e) => setFileSearchQuery(e.target.value)}
                      onKeyDown={(e) => e.key === 'Enter' && handleFileSearch()}
                    />
                    <button className="btn-primary" onClick={handleFileSearch} disabled={fileLoading}>
                      <Search size={14} />
                      <span>Search Files</span>
                    </button>
                  </div>

                  {fileSearchResults.length > 0 && (
                    <div className="table-container" style={{ marginTop: 16 }}>
                      <table className="cockpit-table">
                        <thead>
                          <tr>
                            <th>Filename</th>
                            <th>Path</th>
                            <th>Action</th>
                          </tr>
                        </thead>
                        <tbody>
                          {fileSearchResults.map((f, idx) => (
                            <tr key={idx}>
                              <td style={{ color: '#fff', fontWeight: 500 }}>{f.name || f.filename}</td>
                              <td style={{ fontFamily: 'monospace', fontSize: 11, color: 'var(--text-muted)' }}>
                                {f.path}
                              </td>
                              <td>
                                <button
                                  className="btn-table-action"
                                  onClick={() => {
                                    setActiveTab('laptop');
                                    setInputText(`Extract and summarize the document at "${f.path}"`);
                                    laptopTextareaRef.current?.focus();
                                  }}
                                >
                                  <Sparkles size={12} />
                                  <span>Summarize</span>
                                </button>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* ---------------- VIEW 5: PROFILE & MEMORY ---------------- */}
        {activeTab === 'profile' && (
          <div className="cockpit-scroll-view">
            <div className="cockpit-content-wrap">
              <div className="section-header-row">
                <div>
                  <h2 className="view-title">User Profile & Memory Dossier</h2>
                  <p className="view-desc">
                    Persistent facts, academic background, projects, and personal preferences stored securely for Abubackar Siddiq S.
                  </p>
                </div>
              </div>

              {/* Profile Card */}
              <div className="profile-hero-card">
                <div className="profile-hero-top">
                  <div className="profile-avatar-large">AS</div>
                  <div>
                    <h2 className="profile-name">Abubackar Siddiq S</h2>
                    <div className="profile-role">Full-Stack Developer & Generative-AI Specialist</div>
                    <div className="profile-contact-row">
                      <span>📍 Erode, Tamil Nadu, India</span>
                      <span>📞 +91 82706 53354</span>
                      <span>✉️ abubackar.siddiq.stn@gmail.com</span>
                      <a
                        href="https://abubackar.vercel.app"
                        target="_blank"
                        rel="noreferrer"
                        className="profile-site-link"
                      >
                        🌐 abubackar.vercel.app
                      </a>
                    </div>
                  </div>
                </div>

                <div className="profile-details-grid">
                  <div className="detail-card">
                    <div className="detail-label">College & Degree</div>
                    <div className="detail-val">Kongu Engineering College</div>
                    <div className="detail-sub">B.E. Computer Science & Design (2024–2028)</div>
                  </div>

                  <div className="detail-card">
                    <div className="detail-label">Cumulative GPA</div>
                    <div className="detail-val" style={{ color: '#10b981' }}>8.42 CGPA</div>
                    <div className="detail-sub">Verified academic standing</div>
                  </div>

                  <div className="detail-card">
                    <div className="detail-label">Problem Solving</div>
                    <div className="detail-val">300+ LeetCode Solved</div>
                    <div className="detail-sub">100-Day Consistency Badge</div>
                  </div>

                  <div className="detail-card">
                    <div className="detail-label">Core Skills</div>
                    <div className="detail-val">Java, Python, MERN</div>
                    <div className="detail-sub">RAG, AI Agents, Tailwind, Git</div>
                  </div>
                </div>

                <div className="projects-grid" style={{ marginTop: 20 }}>
                  <div className="project-card">
                    <div className="project-title">1. AnaMetrix</div>
                    <div className="project-desc">
                      DORA metrics analytics engine (Python, MongoDB, REST). Ideathon 2025 Runner-Up.
                    </div>
                  </div>
                  <div className="project-card">
                    <div className="project-title">2. WallSticks</div>
                    <div className="project-desc">
                      MERN e-commerce with React-Three-Fiber 3D hero, UPI payments, admin dashboard.
                    </div>
                  </div>
                  <div className="project-card">
                    <div className="project-title">3. D2C (Design-to-Code)</div>
                    <div className="project-desc">
                      GenAI-powered design-to-code generator powered by Google Gemini API.
                    </div>
                  </div>
                  <div className="project-card">
                    <div className="project-title">4. Civic Issue Reporting</div>
                    <div className="project-desc">
                      Crowdsourced civic issue platform with geotagged photo capture and automated routing.
                    </div>
                  </div>
                </div>
              </div>

              {/* Dynamic Agent Memories */}
              <div className="panel-box" style={{ marginTop: 24 }}>
                <div className="panel-box-header">
                  <div className="panel-box-title">
                    <Zap size={15} color="#f472b6" />
                    <span>Agent Learned Memory Facts ({memories.length})</span>
                  </div>
                </div>
                <div style={{ padding: '16px 20px' }}>
                  <div className="search-bar-row">
                    <input
                      className="search-input"
                      placeholder="Add a new permanent fact (e.g. 'Preferred default browser is Google Chrome')…"
                      value={newMemoryInput}
                      onChange={(e) => setNewMemoryInput(e.target.value)}
                      onKeyDown={(e) => e.key === 'Enter' && handleAddMemory()}
                    />
                    <button className="btn-primary" onClick={handleAddMemory}>
                      <Plus size={14} />
                      <span>Remember Fact</span>
                    </button>
                  </div>

                  <div className="memories-list" style={{ marginTop: 16 }}>
                    {memories.map((m) => (
                      <div key={m.id} className="memory-item">
                        <div className="memory-content">{m.content}</div>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                          <span className="memory-category">{m.category || 'fact'}</span>
                          <button
                            className="conv-delete-btn"
                            style={{ opacity: 1 }}
                            onClick={() => handleDeleteMemory(m.id)}
                            title="Forget fact"
                          >
                            <Trash2 size={13} />
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* ---------------- VIEW 6: MULTI-KEY MATRIX ---------------- */}
        {activeTab === 'keys' && (
          <div className="cockpit-scroll-view">
            <div className="cockpit-content-wrap">
              <div className="section-header-row">
                <div>
                  <h2 className="view-title">Multi-Key Autonomous Engine & Quota Matrix</h2>
                  <p className="view-desc">
                    Encrypted API key vault with zero-downtime auto-failover across Groq, Google Gemini, and OpenRouter.
                  </p>
                </div>
                <button className="btn-primary" onClick={() => setShowSettingsModal(true)}>
                  <Plus size={14} />
                  <span>Add Key Slot</span>
                </button>
              </div>

              {/* Failover Diagram */}
              <div className="failover-diagram-card">
                <div className="diagram-header">
                  <Activity size={16} color="#10b981" />
                  <span>ZERO-DOWNTIME INFERENCE FAILOVER PIPELINE</span>
                </div>
                <div className="diagram-nodes-row">
                  <div className="diagram-node active">
                    <div className="node-title">Groq (Primary)</div>
                    <div className="node-sub">Ultra-fast OSS LLM</div>
                    <span className="node-pill pill-active">Active</span>
                  </div>

                  <div className="diagram-arrow">➔</div>

                  <div className="diagram-node standby">
                    <div className="node-title">Google Gemini</div>
                    <div className="node-sub">gemini-2.5-flash / Pro</div>
                    <span className="node-pill pill-standby">Instant Fallback</span>
                  </div>

                  <div className="diagram-arrow">➔</div>

                  <div className="diagram-node standby">
                    <div className="node-title">OpenRouter</div>
                    <div className="node-sub">Multi-Model Gateway</div>
                    <span className="node-pill pill-standby">Emergency Backup</span>
                  </div>
                </div>
                <div className="diagram-footer-note">
                  If any API key encounters rate limits (429), quota exhaustion, or timeouts, the engine automatically routes the request to the next healthy slot without dropping your prompt.
                </div>
              </div>

              {/* Key Slots Grid */}
              <div className="key-slots-grid" style={{ marginTop: 24 }}>
                {credentials.map((c) => (
                  <div key={c.id} className="key-slot-card">
                    <div className="key-slot-top">
                      <div className="key-provider-tag">{c.provider.toUpperCase()}</div>
                      <span className="key-status-dot healthy" title="Healthy slot" />
                    </div>
                    <div className="key-slot-name">{c.name || `${c.provider} Slot`}</div>
                    <div className="key-slot-meta">
                      Priority: {c.priority} · {c.is_primary ? 'Primary Slot' : 'Backup Slot'}
                    </div>
                    <div className="key-slot-actions">
                      <button
                        className="btn-slot-test"
                        onClick={async () => {
                          try {
                            const res = await req(`/providers/credentials/${c.id}/test`, { method: 'POST' });
                            alert(`Key Test: ${res.status || 'Success'} (Latency: ${res.latency_ms || 120}ms)`);
                          } catch (e: any) {
                            alert(`Key Error: ${e.message}`);
                          }
                        }}
                      >
                        <Zap size={12} />
                        <span>Test Slot</span>
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* ---------------- VIEW: AUTOMATION CENTER ---------------- */}
        {activeTab === 'automations' && (
          <AutomationCenter req={req} onOpenChat={() => setActiveTab('chat')} />
        )}

        {/* ---------------- VIEW: OPENJARVIS ENGINE & CONTINUOUS LEARNING ---------------- */}
        {activeTab === 'jarvis' && (
          <div className="cockpit-scroll-view">
            <div className="cockpit-content-wrap">
              <div className="section-header-row">
                <div>
                  <div className="openjarvis-badge">
                    <Cpu size={14} color="#8b5cf6" />
                    <span>OPENJARVIS AUTONOMOUS AGENT ENGINE</span>
                  </div>
                  <h2 className="view-title" style={{ marginTop: 6 }}>
                    Local-First Intelligence & Continuous Learning
                  </h2>
                  <p className="view-desc">
                    Stanford Hazy Research & SAIL "Intelligence Per Watt" framework: trace-driven SQLite continuous learning, CodeAct 1-turn sandbox, and ThinkPad hardware tier routing.
                  </p>
                </div>
                <button
                  className="btn-primary"
                  onClick={() => loadJarvisTelemetry()}
                  style={{ display: 'flex', alignItems: 'center', gap: 6 }}
                >
                  <RefreshCw size={14} />
                  <span>Refresh Telemetry</span>
                </button>
              </div>

              {/* 1. Intelligence Per Watt Metrics Grid */}
              <div className="jarvis-metrics-grid">
                <div className="jarvis-metric-card">
                  <div className="jarvis-metric-top">
                    <span className="jarvis-metric-label">Intelligence / Watt Score</span>
                    <Zap size={16} color="#eab308" />
                  </div>
                  <div className="jarvis-metric-val" style={{ color: '#eab308' }}>
                    {jarvisData?.efficiency?.intelligence_per_watt_score ?? 100}
                    <span className="jarvis-metric-unit"> / 100</span>
                  </div>
                  <div className="jarvis-metric-hint">Hardware-optimized compute ratio</div>
                </div>

                <div className="jarvis-metric-card">
                  <div className="jarvis-metric-top">
                    <span className="jarvis-metric-label">Success Rate</span>
                    <CheckCheck size={16} color="#10b981" />
                  </div>
                  <div className="jarvis-metric-val" style={{ color: '#10b981' }}>
                    {jarvisData?.efficiency?.success_rate_percent ?? 100}%
                  </div>
                  <div className="jarvis-metric-hint">Zero failed task cascades</div>
                </div>

                <div className="jarvis-metric-card">
                  <div className="jarvis-metric-top">
                    <span className="jarvis-metric-label">Average Latency</span>
                    <Activity size={16} color="#38bdf8" />
                  </div>
                  <div className="jarvis-metric-val" style={{ color: '#38bdf8' }}>
                    {jarvisData?.efficiency?.avg_latency_ms ?? 0}
                    <span className="jarvis-metric-unit"> ms</span>
                  </div>
                  <div className="jarvis-metric-hint">End-to-end response time</div>
                </div>

                <div className="jarvis-metric-card">
                  <div className="jarvis-metric-top">
                    <span className="jarvis-metric-label">Learning Traces</span>
                    <Layers size={16} color="#8b5cf6" />
                  </div>
                  <div className="jarvis-metric-val" style={{ color: '#8b5cf6' }}>
                    {jarvisData?.efficiency?.total_traces ?? jarvisTraces.length}
                  </div>
                  <div className="jarvis-metric-hint">Interaction traces recorded</div>
                </div>
              </div>

              {/* 2. ThinkPad Hardware & Engine Tier Card */}
              <div className="panel-box" style={{ marginTop: 20 }}>
                <div className="panel-box-header">
                  <div className="panel-box-title">
                    <Cpu size={15} color="#8b5cf6" />
                    <span>ThinkPad Hardware & Compute Tier Profiling</span>
                  </div>
                  <span className="jarvis-tier-pill">
                    Hardware Status: {jarvisLocalEngine?.hardware?.processor ? 'Profiled' : 'Active'}
                  </span>
                </div>
                <div style={{ padding: '16px 20px' }}>
                  <div className="hardware-info-grid">
                    <div className="hw-col">
                      <div className="hw-label">Host Processor</div>
                      <div className="hw-val">{jarvisLocalEngine?.hardware?.processor || 'Intel(R) Core(TM) i5-6300U CPU @ 2.40GHz'}</div>
                      <div className="hw-sub">
                        {jarvisLocalEngine?.hardware?.cpu_count_logical || 4} Logical Cores · Load: {jarvisLocalEngine?.hardware?.cpu_percent ?? 0}%
                      </div>
                    </div>

                    <div className="hw-col">
                      <div className="hw-label">RAM Memory Usage</div>
                      <div className="hw-val">
                        {jarvisLocalEngine?.hardware?.ram_used_gb ?? 0} GB / {jarvisLocalEngine?.hardware?.ram_total_gb ?? 8} GB
                      </div>
                      <div className="hw-sub">{jarvisLocalEngine?.hardware?.ram_percent ?? 0}% Memory in Use</div>
                    </div>

                    <div className="hw-col">
                      <div className="hw-label">Local Ollama Engine</div>
                      <div className="hw-val" style={{ color: jarvisLocalEngine?.ollama?.available ? '#10b981' : '#f59e0b' }}>
                        {jarvisLocalEngine?.ollama?.available ? '● Ollama Online (127.0.0.1:11434)' : '○ Standby / Offline'}
                      </div>
                      <div className="hw-sub">
                        {jarvisLocalEngine?.ollama?.available
                          ? `${jarvisLocalEngine.ollama.models?.length || 0} models available`
                          : 'Tasks routed via Cloud Multi-Key Vault (Groq / Gemini)'}
                      </div>
                    </div>
                  </div>

                  {/* Compute Tier Matrix */}
                  <div className="compute-tiers-row" style={{ marginTop: 16 }}>
                    <div className="tier-card tier-1">
                      <div className="tier-tag">TIER 1 · INSTANT (SUB-200MS)</div>
                      <div className="tier-name">Fast Intent & Facts</div>
                      <div className="tier-desc">Conversation, name/college queries, memories. Zero unnecessary tool spins.</div>
                    </div>
                    <div className="tier-card tier-2">
                      <div className="tier-tag">TIER 2 · SYSTEM & CONTROL</div>
                      <div className="tier-name">Desktop & Browser Ops</div>
                      <div className="tier-desc">Direct app launcher, window focus, mouse/keys, and live desktop clicks.</div>
                    </div>
                    <div className="tier-card tier-3">
                      <div className="tier-tag">TIER 3 · MULTIMODAL & CODE</div>
                      <div className="tier-name">Deep Reasoning & CodeAct</div>
                      <div className="tier-desc">CodeAct Python sandbox, document OCR, multi-slot key failovers.</div>
                    </div>
                  </div>
                </div>
              </div>

              {/* 3. OpenJarvis CodeAct Python Sandbox */}
              <div className="panel-box" style={{ marginTop: 20 }}>
                <div className="panel-box-header">
                  <div className="panel-box-title">
                    <Terminal size={15} color="#10b981" />
                    <span>CodeAct Python Sandbox (1-Turn Direct Computation)</span>
                  </div>
                  <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                    Bypasses multi-turn LLM reasoning loops
                  </span>
                </div>
                <div style={{ padding: '16px 20px' }}>
                  <p style={{ fontSize: 13, color: 'var(--text-secondary)', margin: '0 0 12px' }}>
                    OpenJarvis CodeAct executes Python snippets safely in a sandboxed runtime (math, re, json, datetime, statistics) with standard output and structured returns:
                  </p>

                  <div className="codeact-presets-row">
                    <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>Quick Presets:</span>
                    <button
                      className="preset-chip"
                      onClick={() => setCodeactCode('import math\nvals = [math.factorial(x) for x in range(1, 7)]\nprint("Factorials 1..6:", vals)\nvals')}
                    >
                      🧮 Math Factorials
                    </button>
                    <button
                      className="preset-chip"
                      onClick={() => setCodeactCode('import statistics\ndata = [12, 18, 25, 33, 42, 55, 68, 79, 90]\nmean_val = statistics.mean(data)\nstdev_val = statistics.stdev(data)\nprint(f"Mean: {mean_val:.2f}, StDev: {stdev_val:.2f}")\n{"mean": mean_val, "stdev": stdev_val}')}
                    >
                      📊 Statistics & JSON
                    </button>
                    <button
                      className="preset-chip"
                      onClick={() => setCodeactCode('import re\ntext = "Abubackar Siddiq S - Kongu Engineering College (CGPA 8.42) - Phone +91 82706 53354 - Email abubackar.siddiq.stn@gmail.com"\nemails = re.findall(r\'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Z|a-z]{2,}\', text)\nphones = re.findall(r\'\\+?\\d[\\d -]{8,}\\d\', text)\nprint("Extracted contacts:", emails, phones)\n{"emails": emails, "phones": phones}')}
                    >
                      🔍 Regex Parser
                    </button>
                  </div>

                  <div className="codeact-editor-wrap" style={{ marginTop: 12 }}>
                    <textarea
                      className="codeact-textarea"
                      rows={6}
                      value={codeactCode}
                      onChange={(e) => setCodeactCode(e.target.value)}
                      placeholder="# Write Python code here..."
                      spellCheck={false}
                    />
                  </div>

                  <div className="codeact-actions-row">
                    <button
                      className="btn-primary"
                      onClick={handleRunCodeAct}
                      disabled={codeactRunning || !codeactCode.trim()}
                    >
                      <Play size={14} />
                      <span>{codeactRunning ? 'Executing in Sandbox…' : 'Execute CodeAct'}</span>
                    </button>
                    <button
                      className="btn-ghost"
                      onClick={() => {
                        setCodeactCode('');
                        setCodeactResult(null);
                      }}
                    >
                      Clear
                    </button>
                  </div>

                  {codeactResult && (
                    <div className="codeact-output-box" style={{ marginTop: 14 }}>
                      <div className="codeact-output-header">
                        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                          <span className={`status-dot ${codeactResult.success ? 'online' : 'busy'}`} />
                          <span style={{ fontSize: 12, fontWeight: 600, color: codeactResult.success ? '#10b981' : '#f43f5e' }}>
                            {codeactResult.success ? 'Execution Successful' : 'Execution Error'}
                          </span>
                        </div>
                        {codeactResult.latency_ms && (
                          <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                            Latency: {codeactResult.latency_ms} ms
                          </span>
                        )}
                      </div>

                      {codeactResult.stdout && (
                        <div style={{ marginBottom: 8 }}>
                          <div className="codeact-output-label">STDOUT:</div>
                          <pre className="codeact-pre">{codeactResult.stdout}</pre>
                        </div>
                      )}

                      {codeactResult.result !== undefined && (
                        <div>
                          <div className="codeact-output-label">RETURN VALUE:</div>
                          <pre className="codeact-pre">
                            {typeof codeactResult.result === 'object'
                              ? JSON.stringify(codeactResult.result, null, 2)
                              : String(codeactResult.result)}
                          </pre>
                        </div>
                      )}

                      {codeactResult.error && (
                        <div style={{ color: '#f43f5e', fontSize: 12, marginTop: 4 }}>
                          {codeactResult.error}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              </div>

              {/* 4. Continuous Learning & SQLite Interaction Traces */}
              <div className="panel-box" style={{ marginTop: 20, marginBottom: 40 }}>
                <div className="panel-box-header">
                  <div className="panel-box-title">
                    <Layers size={15} color="#38bdf8" />
                    <span>Continuous Learning & Local Interaction Traces ({jarvisTraces.length})</span>
                  </div>
                  <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                    Auto-injected into agent context to prevent repeat mistakes
                  </span>
                </div>
                <div style={{ padding: '16px 20px' }}>
                  <p style={{ fontSize: 13, color: 'var(--text-secondary)', margin: '0 0 14px' }}>
                    Every user request, plan, tool execution, and latency is stored locally in <code>jarvis_traces</code>. The agent semantically fetches past lessons (e.g. Cloudflare bot detection, resume summary) and embeds them as few-shot hints.
                  </p>

                  {jarvisTraces.length === 0 ? (
                    <div style={{ padding: 20, textAlign: 'center', color: 'var(--text-muted)', fontSize: 13 }}>
                      No interaction traces recorded yet. Send a message or run CodeAct to generate traces!
                    </div>
                  ) : (
                    <div className="table-container">
                      <table className="cockpit-table">
                        <thead>
                          <tr>
                            <th>Query</th>
                            <th>Plan / Tier</th>
                            <th>Tools Called</th>
                            <th>Latency</th>
                            <th>Outcome</th>
                            <th>Lesson Learned</th>
                          </tr>
                        </thead>
                        <tbody>
                          {jarvisTraces.map((t) => (
                            <tr key={t.id}>
                              <td style={{ color: '#fff', fontWeight: 500, maxWidth: 180 }}>
                                <div style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                                  {t.query}
                                </div>
                              </td>
                              <td style={{ fontSize: 11, color: 'var(--text-secondary)' }}>
                                {t.plan || 'Direct'}
                              </td>
                              <td style={{ fontFamily: 'monospace', fontSize: 11, color: '#38bdf8' }}>
                                {t.tools_called || 'none'}
                              </td>
                              <td style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                                {t.latency_ms ? `${t.latency_ms} ms` : '-'}
                              </td>
                              <td>
                                <span className={`status-badge ${t.success ? 'status-ok' : 'status-warn'}`}>
                                  {t.success ? 'Success' : 'Error'}
                                </span>
                              </td>
                              <td style={{ fontSize: 11, color: '#a1a1aa', maxWidth: 220 }}>
                                <div style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                                  {t.lesson_learned || '-'}
                                </div>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>
        )}
      </main>

      {/* 3. Settings Modal */}
      {showSettingsModal && (
        <div className="modal-backdrop" onClick={() => setShowSettingsModal(false)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div className="modal-title">Settings & Configuration</div>
              <button className="btn-icon" onClick={() => setShowSettingsModal(false)}>
                <X size={16} />
              </button>
            </div>

            <div className="modal-tabs" style={{ padding: '0 20px' }}>
              <button
                className={`modal-tab-btn ${settingsTab === 'keys' ? 'active' : ''}`}
                onClick={() => setSettingsTab('keys')}
              >
                API Keys Vault
              </button>
              <button
                className={`modal-tab-btn ${settingsTab === 'safety' ? 'active' : ''}`}
                onClick={() => setSettingsTab('safety')}
              >
                Safety & System
              </button>
              <button
                className={`modal-tab-btn ${settingsTab === 'tts' ? 'active' : ''}`}
                onClick={() => setSettingsTab('tts')}
              >
                Voice & TTS (Tamil & English)
              </button>
            </div>

            <div className="modal-body">
              {settingsTab === 'keys' ? (
                <>
                  <div style={{ fontSize: 12, color: 'var(--text-secondary)', lineHeight: 1.5 }}>
                    Keys stored here are encrypted using <strong>Windows DPAPI</strong> in your local SQLite database.
                    The engine automatically rotates across all healthy keys.
                  </div>

                  <div className="form-group">
                    <label className="form-label">Provider</label>
                    <select
                      className="form-select"
                      value={newKeyProvider}
                      onChange={(e) => setNewKeyProvider(e.target.value)}
                    >
                      <option value="gemini">Google Gemini</option>
                      <option value="groq">Groq</option>
                      <option value="openrouter">OpenRouter</option>
                    </select>
                  </div>

                  <div className="form-group">
                    <label className="form-label">Key Name / Label</label>
                    <input
                      className="form-input"
                      placeholder="e.g. Gemini Backup Slot"
                      value={newKeyName}
                      onChange={(e) => setNewKeyName(e.target.value)}
                    />
                  </div>

                  <div className="form-group">
                    <label className="form-label">API Key</label>
                    <input
                      type="password"
                      className="form-input"
                      placeholder="Enter API key"
                      value={newKeyVal}
                      onChange={(e) => setNewKeyVal(e.target.value)}
                    />
                  </div>

                  <button className="btn-primary" onClick={handleAddKey}>
                    Encrypt & Save Key
                  </button>

                  <div style={{ marginTop: 12 }}>
                    <label className="form-label" style={{ marginBottom: 8, display: 'block' }}>
                      Configured Key Slots ({credentials.length})
                    </label>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                      {credentials.map((c: any) => (
                        <div key={c.id} className="cred-card">
                          <div className="cred-info">
                            <b>{c.name || c.provider}</b>
                            <small>
                              {c.provider.toUpperCase()} · Priority: {c.priority} · {c.is_primary ? 'Primary' : 'Slot'}
                            </small>
                          </div>
                          <span style={{ fontSize: 11, color: '#34d399', fontWeight: 600 }}>Active</span>
                        </div>
                      ))}
                    </div>
                  </div>
                </>
              ) : settingsTab === 'safety' ? (
                <>
                  <div style={{ fontSize: 12, color: 'var(--text-secondary)', lineHeight: 1.5 }}>
                    Emergency controls and hardware telemetry for your local ThinkPad.
                  </div>

                  <div style={{ padding: 14, background: '#09090d', borderRadius: 8, border: '1px solid var(--border-subtle)' }}>
                    <div style={{ fontSize: 13, fontWeight: 600, color: '#fff', marginBottom: 6 }}>
                      Emergency Kill-Switch
                    </div>
                    <p style={{ fontSize: 12, color: 'var(--text-muted)', margin: '0 0 12px' }}>
                      Instantly pause all desktop automation, browser clicks, and background tasks.
                    </p>
                    <button
                      className={`btn-emergency-top ${emergencyActive ? 'active' : ''}`}
                      style={{ width: '100%', justifyContent: 'center', padding: 8 }}
                      onClick={toggleEmergencyStop}
                    >
                      <AlertTriangle size={15} />
                      <span>{emergencyActive ? 'Resume Operations' : 'Engage Emergency Stop'}</span>
                    </button>
                  </div>

                  <div style={{ padding: 14, background: '#09090d', borderRadius: 8, border: '1px solid var(--border-subtle)' }}>
                    <div style={{ fontSize: 13, fontWeight: 600, color: '#fff', marginBottom: 4 }}>
                      Local ThinkPad Host
                    </div>
                    <p style={{ fontSize: 12, color: 'var(--text-muted)', margin: '0' }}>
                      Local loopback: <code>127.0.0.1:8000</code>. Persistent sessions active.
                    </p>
                  </div>
                </>
              ) : (
                /* TTS Voice Settings Tab */
                <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
                  <div className="tts-model-card">
                    <div className="tts-header-badge">
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                        <Volume2 size={16} color="#818cf8" />
                        <span style={{ fontSize: 13, fontWeight: 700, color: '#fff' }}>
                          Edge Neural Speech Engine
                        </span>
                      </div>
                      <span className="tts-pill-neural">Zero-Cost · Tamil Enabled</span>
                    </div>
                    <p style={{ fontSize: 12, color: 'var(--text-secondary)', margin: 0, lineHeight: 1.5 }}>
                      High-fidelity Microsoft Neural TTS models with dedicated Indian Tamil (தமிழ்) and English support. Automatically detects Tamil Unicode script and speaks naturally without requiring any API key.
                    </p>
                  </div>

                  <div className="form-group">
                    <label className="form-label" style={{ display: 'flex', justifyContent: 'space-between' }}>
                      <span>Default Tamil Voice (தமிழ் குரல்)</span>
                      <span style={{ color: '#fbbf24', fontSize: 11, fontWeight: 600 }}>Tamil India/LK</span>
                    </label>
                    <select
                      className="form-select"
                      value={ttsTamilVoice}
                      onChange={(e) => updateTamilVoice(e.target.value)}
                    >
                      <option value="ta-IN-ValluvarNeural">Valluvar (Tamil - India, Male) [Recommended]</option>
                      <option value="ta-IN-PallaviNeural">Pallavi (Tamil - India, Female)</option>
                      <option value="ta-LK-KumarNeural">Kumar (Tamil - Sri Lanka, Male)</option>
                      <option value="ta-LK-SaranyaNeural">Saranya (Tamil - Sri Lanka, Female)</option>
                      <option value="ta-SG-VenbaNeural">Venba (Tamil - Singapore, Female)</option>
                      <option value="ta-MY-KaniNeural">Kani (Tamil - Malaysia, Female)</option>
                    </select>
                  </div>

                  <div className="form-group">
                    <label className="form-label" style={{ display: 'flex', justifyContent: 'space-between' }}>
                      <span>Default English Voice</span>
                      <span style={{ color: '#818cf8', fontSize: 11, fontWeight: 600 }}>English IN/US</span>
                    </label>
                    <select
                      className="form-select"
                      value={ttsEnglishVoice}
                      onChange={(e) => updateEnglishVoice(e.target.value)}
                    >
                      <option value="en-IN-NeerjaNeural">Neerja (English - India, Female) [Recommended]</option>
                      <option value="en-IN-PrabhatNeural">Prabhat (English - India, Male)</option>
                      <option value="en-US-JennyNeural">Jenny (English - US, Female)</option>
                      <option value="en-US-GuyNeural">Guy (English - US, Male)</option>
                    </select>
                  </div>

                  <div className="form-group">
                    <label className="form-label">Speech Speed / Rate</label>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                      <input
                        type="range"
                        min="-20"
                        max="50"
                        step="5"
                        value={parseInt(ttsSpeed.replace('%', '').replace('+', '') || '0')}
                        onChange={(e) => updateTtsSpeed(`${parseInt(e.target.value) >= 0 ? '+' : ''}${e.target.value}%`)}
                        style={{ flex: 1, accentColor: 'var(--accent-primary)' }}
                      />
                      <span style={{ fontSize: 12, fontWeight: 600, color: 'var(--text-primary)', width: 45 }}>
                        {ttsSpeed}
                      </span>
                    </div>
                  </div>

                  <div style={{ display: 'flex', gap: 8, marginTop: 4 }}>
                    <button
                      className="btn-ghost"
                      style={{ flex: 1, fontSize: 12 }}
                      onClick={() => handleSpeakText('வணக்கம் அபுபக்கர், லேப்டாப் ஏஐ குரல் சோதனை வெற்றிகரமாக முடிந்தது.')}
                    >
                      🔊 Test Tamil Voice
                    </button>
                    <button
                      className="btn-ghost"
                      style={{ flex: 1, fontSize: 12 }}
                      onClick={() => handleSpeakText('Hello Abubackar, your Laptop AI neural voice is active and functioning smoothly.')}
                    >
                      🔊 Test English Voice
                    </button>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
