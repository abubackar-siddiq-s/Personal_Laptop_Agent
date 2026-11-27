import React, { useState, useEffect, useRef } from 'react';
import AutomationCenter from './components/AutomationCenter';
import {
  Sparkles,
  Send,
  Plus,
  Trash2,
  Settings,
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
  Terminal,
  Volume2,
  VolumeX,
  Paperclip,
  Square,
  ArrowLeft,
  Maximize2,
  Minimize2,
} from 'lucide-react';

const API = 'http://127.0.0.1:8000/api';

// --- Minimalist Zero-Dependency Markdown Parser ---
function formatInline(text: string): React.ReactNode[] {
  if (!text) return [];
  const parts = text.split(/(`[^`]+`|\*\*[^*]+\*\*|\*[^*]+\*|\[[^\]]+\]\([^)]+\))/g);

  return parts.map((part, idx) => {
    if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      return (
        <code key={idx} className="inline-code">
          {part.slice(1, -1)}
        </code>
      );
    }
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return <strong key={idx}>{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith('*') && part.endsWith('*') && part.length > 2) {
      return <em key={idx}>{part.slice(1, -1)}</em>;
    }
    if (part.startsWith('[') && part.includes('](') && part.endsWith(')')) {
      const match = part.match(/\[(.*?)\]\((.*?)\)/);
      if (match) {
        return (
          <a
            key={idx}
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
    return part;
  });
}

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

function MarkdownTextBlock({ text }: { text: string }) {
  const lines = text.split('\n');
  const elements: React.ReactNode[] = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];

    if (line.trim().startsWith('|') && i + 1 < lines.length && lines[i + 1].includes('|-')) {
      const tableLines: string[] = [];
      while (i < lines.length && lines[i].trim().startsWith('|')) {
        tableLines.push(lines[i]);
        i++;
      }
      elements.push(<MarkdownTable key={`table-${i}`} lines={tableLines} />);
      continue;
    }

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

    if (line.startsWith('> ')) {
      elements.push(
        <blockquote key={i} className="markdown-quote">
          {formatInline(line.slice(2))}
        </blockquote>
      );
      i++;
      continue;
    }

    if (line.trim().startsWith('• ') || line.trim().startsWith('- ') || line.trim().startsWith('* ')) {
      const listItems: string[] = [];
      while (
        i < lines.length &&
        (lines[i].trim().startsWith('• ') || lines[i].trim().startsWith('- ') || lines[i].trim().startsWith('* '))
      ) {
        listItems.push(lines[i].trim().replace(/^[•\-*]\s+/, ''));
        i++;
      }
      elements.push(
        <ul key={`ul-${i}`} className="markdown-list">
          {listItems.map((item, idx) => (
            <li key={idx}>{formatInline(item)}</li>
          ))}
        </ul>
      );
      continue;
    }

    if (/^\d+\.\s+/.test(line.trim())) {
      const listItems: string[] = [];
      while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
        listItems.push(lines[i].trim().replace(/^\d+\.\s+/, ''));
        i++;
      }
      elements.push(
        <ol key={`ol-${i}`} className="markdown-ordered-list">
          {listItems.map((item, idx) => (
            <li key={idx}>{formatInline(item)}</li>
          ))}
        </ol>
      );
      continue;
    }

    if (line.trim().length > 0) {
      elements.push(<p key={i}>{formatInline(line)}</p>);
    }
    i++;
  }

  return <>{elements}</>;
}

function renderMarkdown(content: string) {
  if (!content) return null;
  const blocks = content.split(/(```[\s\S]*?```)/g);

  return (
    <div className="markdown-body">
      {blocks.map((block, idx) => {
        if (block.startsWith('```') && block.endsWith('```')) {
          const firstLineEnd = block.indexOf('\n');
          const lang = block.slice(3, firstLineEnd).trim();
          const code = block.slice(firstLineEnd + 1, -3);
          return <CodeBlock key={idx} code={code} lang={lang} />;
        }
        return <MarkdownTextBlock key={idx} text={block} />;
      })}
    </div>
  );
}

// --- Contextual Action Interface ---
export interface ContextualAction {
  id: string;
  type: 'browser' | 'app' | 'desktop' | 'file' | 'codeact' | 'generic';
  title: string;
  target?: string;
  status: 'running' | 'success' | 'approval_required' | 'failed';
  steps: Array<{
    id: string;
    text: string;
    status: 'pending' | 'active' | 'completed' | 'failed';
    timestamp: string;
    detail?: string;
  }>;
  result?: any;
  approval?: any;
  screenshotUrl?: string | null;
  logs?: string[];
}

export default function App() {
  // 1. Session & Connectivity
  const [isReady, setIsReady] = useState<boolean>(false);
  const [connectingMsg, setConnectingMsg] = useState<string>('Connecting to local ThinkPad backend…');

  // 2. Navigation & Views
  // Default is 'chat' (the primary interface). Secondary full workspaces: 'automations'
  const [activeWorkspace, setActiveWorkspace] = useState<'chat' | 'automations'>('chat');
  const [sidebarOpen, setSidebarOpen] = useState<boolean>(true);
  const [searchConvQuery, setSearchConvQuery] = useState<string>('');

  // 3. Conversation & Chat State
  const [conversations, setConversations] = useState<any[]>([]);
  const [cid, setCid] = useState<number | null>(null);
  const [messages, setMessages] = useState<any[]>([]);
  const [inputText, setInputText] = useState<string>('');
  const [isGenerating, setIsGenerating] = useState<boolean>(false);
  const abortControllerRef = useRef<AbortController | null>(null);

  // 4. Contextual Action Sidebar (Right Side)
  const [isContextualSidebarOpen, setIsContextualSidebarOpen] = useState<boolean>(false);
  const [activeAction, setActiveAction] = useState<ContextualAction | null>(null);
  const [latestScreenshotUrl, setLatestScreenshotUrl] = useState<string | null>(null);
  const [zoomedScreenshot, setZoomedScreenshot] = useState<string | null>(null);

  // 5. Approvals & System Safety
  const [pendingApprovals, setPendingApprovals] = useState<any[]>([]);
  const [emergencyActive, setEmergencyActive] = useState<boolean>(false);

  // 6. Settings Modal
  const [showSettingsModal, setShowSettingsModal] = useState<boolean>(false);
  const [settingsTab, setSettingsTab] = useState<'keys' | 'safety' | 'tts'>('keys');
  const [credentials, setCredentials] = useState<any[]>([]);
  const [newKeyProvider, setNewKeyProvider] = useState<string>('gemini');
  const [newKeyName, setNewKeyName] = useState<string>('');
  const [newKeyVal, setNewKeyVal] = useState<string>('');

  // 7. Secondary Modals (Personalization & Telemetry)
  const [showPersonalizationModal, setShowPersonalizationModal] = useState<boolean>(false);
  const [memories, setMemories] = useState<any[]>([]);
  const [newMemoryInput, setNewMemoryInput] = useState<string>('');
  const [showTelemetryModal, setShowTelemetryModal] = useState<boolean>(false);
  const [jarvisTraces, setJarvisTraces] = useState<any[]>([]);

  // 8. Voice & Text-to-Speech (Tamil & English Neural)
  const [playingMessageIdx, setPlayingMessageIdx] = useState<number | null>(null);
  const currentAudioRef = useRef<HTMLAudioElement | null>(null);
  const [autoSpeakEnabled, setAutoSpeakEnabled] = useState<boolean>(() => {
    return localStorage.getItem('laptop_ai_auto_speak') === 'true';
  });
  const [ttsTamilVoice, setTtsTamilVoice] = useState<string>(() => {
    return localStorage.getItem('laptop_ai_tts_tamil_voice') || 'ta-IN-ValluvarNeural';
  });
  const [ttsEnglishVoice, setTtsEnglishVoice] = useState<string>(() => {
    return localStorage.getItem('laptop_ai_tts_english_voice') || 'en-IN-NeerjaNeural';
  });
  const [ttsSpeed, setTtsSpeed] = useState<number>(() => {
    return parseFloat(localStorage.getItem('laptop_ai_tts_speed') || '1.0');
  });
  const [isTestingSpeech, setIsTestingSpeech] = useState<boolean>(false);

  // References
  const chatBottomRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Auto-scroll chat to bottom
  const scrollToBottom = () => {
    chatBottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isGenerating, pendingApprovals]);

  // Adjust textarea height dynamically
  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 180)}px`;
    }
  }, [inputText]);

  // Authenticated API Request Wrapper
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

  // --- Initial Handshake & Session Provisioning ---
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
        await new Promise((r) => setTimeout(r, 600));
      }

      if (!ready) {
        if (isMounted) setConnectingMsg('Engine unavailable. Check if backend is running on 127.0.0.1:8000.');
        return;
      }

      try {
        const sess = await fetch(API + '/auth/session', { credentials: 'include' });
        const sData = await sess.json().catch(() => ({}));

        if (!sess.ok || sData.authenticated !== true) {
          await fetch(API + '/auth/setup', {
            method: 'POST',
            credentials: 'include',
            headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'LAPTOP_AI' },
            body: JSON.stringify({ setup_ticket: 'local' }),
          });
        }
      } catch (_) {}

      // Initial Data Fetch
      try {
        const [convList, apprs, emStatus, creds] = await Promise.all([
          req('/conversations').catch(() => []),
          req('/approvals').catch(() => []),
          req('/emergency/status').catch(() => ({ emergency_stopped: false })),
          req('/providers/credentials').catch(() => []),
        ]);

        if (isMounted) {
          if (Array.isArray(convList)) setConversations(convList);
          if (Array.isArray(apprs)) setPendingApprovals(apprs);
          setEmergencyActive(emStatus?.emergency_stopped || false);
          if (Array.isArray(creds)) setCredentials(creds);
          setIsReady(true);
        }
      } catch (_) {
        if (isMounted) setIsReady(true);
      }
    }

    initHandshake();
    return () => {
      isMounted = false;
    };
  }, []);

  // Poll pending approvals periodically
  useEffect(() => {
    if (!isReady) return;
    const interval = setInterval(async () => {
      try {
        const apprs = await req('/approvals').catch(() => []);
        if (Array.isArray(apprs)) setPendingApprovals(apprs);
      } catch (_) {}
    }, 4000);
    return () => clearInterval(interval);
  }, [isReady]);

  // Fetch real desktop screenshot for Contextual Sidebar
  async function refreshDesktopScreenshot() {
    try {
      const res = await req('/desktop/screenshot', { method: 'POST' });
      if (res?.screenshot_url) {
        const fullUrl = res.screenshot_url.startsWith('http')
          ? res.screenshot_url
          : `http://127.0.0.1:8000${res.screenshot_url}`;
        setLatestScreenshotUrl(fullUrl);
        return fullUrl;
      }
    } catch (_) {}
    return null;
  }

  // --- Voice / TTS Synthesis & Playback ---
  const stopCurrentAudio = () => {
    if (currentAudioRef.current) {
      currentAudioRef.current.pause();
      currentAudioRef.current.currentTime = 0;
      currentAudioRef.current = null;
    }
    setPlayingMessageIdx(null);
    setIsTestingSpeech(false);
  };

  const handleSpeakText = async (text: string, msgIdx: number | null = null, forceVoice?: string) => {
    if (msgIdx !== null && playingMessageIdx === msgIdx) {
      stopCurrentAudio();
      return;
    }

    stopCurrentAudio();
    if (!text || !text.trim()) return;

    if (msgIdx !== null) {
      setPlayingMessageIdx(msgIdx);
    } else {
      setIsTestingSpeech(true);
    }

    try {
      const isTamil = /[\u0B80-\u0BFF]/.test(text);
      const chosenVoice = forceVoice || (isTamil ? ttsTamilVoice : ttsEnglishVoice);

      const resp = await fetch(`${API}/tts/speak`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          text,
          voice: chosenVoice,
          speed: ttsSpeed,
          auto_detect: !forceVoice,
        }),
      });

      if (!resp.ok) throw new Error(`TTS HTTP error: ${resp.status}`);

      const blob = await resp.blob();
      const audioUrl = URL.createObjectURL(blob);
      const audio = new Audio(audioUrl);
      currentAudioRef.current = audio;

      audio.onended = () => {
        setPlayingMessageIdx(null);
        setIsTestingSpeech(false);
        URL.revokeObjectURL(audioUrl);
      };

      audio.onerror = () => {
        setPlayingMessageIdx(null);
        setIsTestingSpeech(false);
        URL.revokeObjectURL(audioUrl);
      };

      await audio.play();
    } catch (err) {
      console.error('TTS playback error:', err);
      setPlayingMessageIdx(null);
      setIsTestingSpeech(false);
    }
  };

  const toggleAutoSpeak = () => {
    setAutoSpeakEnabled((prev) => {
      const next = !prev;
      localStorage.setItem('laptop_ai_auto_speak', String(next));
      return next;
    });
  };

  const updateTamilVoice = (v: string) => {
    setTtsTamilVoice(v);
    localStorage.setItem('laptop_ai_tts_tamil_voice', v);
  };

  const updateEnglishVoice = (v: string) => {
    setTtsEnglishVoice(v);
    localStorage.setItem('laptop_ai_tts_english_voice', v);
  };

  const updateTtsSpeed = (s: number) => {
    setTtsSpeed(s);
    localStorage.setItem('laptop_ai_tts_speed', String(s));
  };

  // --- Conversation Controls ---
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
    setActiveAction(null);
    setIsContextualSidebarOpen(false);
    textareaRef.current?.focus();
  }

  async function deleteConversation(e: React.MouseEvent, id: number) {
    e.stopPropagation();
    try {
      await req(`/conversations/${id}`, { method: 'DELETE' });
      setConversations((prev) => prev.filter((c) => c.id !== id));
      if (cid === id) startNewChat();
    } catch (_) {}
  }

  // --- Send Message & Real-Time Action Lifecycle ---
  async function handleSend() {
    const text = inputText.trim();
    if (!text || isGenerating) return;

    setInputText('');
    if (textareaRef.current) textareaRef.current.style.height = 'auto';

    // Optimistic user message append
    const userMsg = {
      role: 'user',
      content: text,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };
    setMessages((prev) => [...prev, userMsg]);
    setIsGenerating(true);

    // 1. Detect Action Intent to provide immediate visual feedback in Contextual Sidebar
    const lower = text.toLowerCase();
    const isUrlAction = /https?:\/\/|www\.|\.com|\.org|\.net|\.app|open\s+(website|browser|url|site)/i.test(lower);
    const isAppAction = /open\s+(notepad|code|vs\s*code|explorer|calc|terminal|chrome|edge)/i.test(lower);
    const isFileAction = /pdf|docx|xlsx|resume|document|read file|extract text/i.test(lower);
    const isDesktopAction = /screen|window|click|type|scroll|ocr|what is on/i.test(lower);

    let initialAction: ContextualAction | null = null;
    const nowTime = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });

    if (isUrlAction) {
      const urlMatch = text.match(/(https?:\/\/[^\s]+)/) || text.match(/([a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b[^\s]*)/);
      const targetUrl = urlMatch ? (urlMatch[0].startsWith('http') ? urlMatch[0] : `https://${urlMatch[0]}`) : 'Website URL';
      initialAction = {
        id: `act_${Date.now()}`,
        type: 'browser',
        title: 'Desktop Browser Launch',
        target: targetUrl,
        status: 'running',
        steps: [
          { id: '1', text: 'Analyzing instruction & resolving URL target', status: 'completed', timestamp: nowTime },
          { id: '2', text: 'Launching default browser & navigating to target', status: 'active', timestamp: nowTime },
        ],
      };
      setActiveAction(initialAction);
      setIsContextualSidebarOpen(true);
    } else if (isAppAction) {
      initialAction = {
        id: `act_${Date.now()}`,
        type: 'app',
        title: 'Desktop Application Launch',
        target: text.replace(/open\s+/i, '').trim(),
        status: 'running',
        steps: [
          { id: '1', text: 'Resolving Windows process identifier', status: 'completed', timestamp: nowTime },
          { id: '2', text: 'Launching desktop application window', status: 'active', timestamp: nowTime },
        ],
      };
      setActiveAction(initialAction);
      setIsContextualSidebarOpen(true);
    } else if (isFileAction) {
      initialAction = {
        id: `act_${Date.now()}`,
        type: 'file',
        title: 'Document & File Intelligence',
        target: text,
        status: 'running',
        steps: [
          { id: '1', text: 'Locating document in safe file root', status: 'completed', timestamp: nowTime },
          { id: '2', text: 'Extracting content & analyzing structure', status: 'active', timestamp: nowTime },
        ],
      };
      setActiveAction(initialAction);
      setIsContextualSidebarOpen(true);
    } else if (isDesktopAction) {
      initialAction = {
        id: `act_${Date.now()}`,
        type: 'desktop',
        title: 'Desktop Window & Screen Control',
        target: 'Active Windows Screen',
        status: 'running',
        steps: [
          { id: '1', text: 'Inspecting active desktop window context', status: 'completed', timestamp: nowTime },
          { id: '2', text: 'Capturing telemetry & executing action', status: 'active', timestamp: nowTime },
        ],
      };
      setActiveAction(initialAction);
      setIsContextualSidebarOpen(true);
    }

    // 2. Execute with AbortController
    const controller = new AbortController();
    abortControllerRef.current = controller;

    try {
      const res = await req('/chat', {
        method: 'POST',
        signal: controller.signal,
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

      // Add Assistant Message
      const assistantMsg = {
        role: 'assistant',
        content: res.reply,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        tool_executions: res.tool_executions || [],
      };
      setMessages((prev) => [...prev, assistantMsg]);

      // 3. Update Contextual Sidebar from actual backend tool execution records
      const toolExecs = res.tool_executions || [];
      const endTime = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });

      if (toolExecs.length > 0) {
        const lastTool = toolExecs[toolExecs.length - 1];
        const isSuccess = toolExecs.every((t: any) => t.success !== false);
        const hasApproval = toolExecs.some((t: any) => t.approval_id);

        let finalType: ContextualAction['type'] = 'generic';
        let finalTitle = 'System Operation';
        let finalTarget = lastTool.tool_name;

        if (lastTool.tool_name.includes('browser')) {
          finalType = 'browser';
          finalTitle = 'Desktop Browser Launcher';
          finalTarget = lastTool.arguments?.url || 'Default Browser Tab';
        } else if (lastTool.tool_name.includes('app.launch')) {
          finalType = 'app';
          finalTitle = 'Desktop Application';
          finalTarget = lastTool.arguments?.app || 'Windows Process';
        } else if (lastTool.tool_name.includes('vision') || lastTool.tool_name.includes('desktop')) {
          finalType = 'desktop';
          finalTitle = 'Desktop Screen & UI Inspection';
          finalTarget = 'Active Windows Desktop';
        } else if (lastTool.tool_name.includes('files')) {
          finalType = 'file';
          finalTitle = 'Document Intelligence';
          finalTarget = lastTool.arguments?.path || 'Local File';
        } else if (lastTool.tool_name.includes('codeact')) {
          finalType = 'codeact';
          finalTitle = 'Python CodeAct Sandbox';
          finalTarget = '1-Turn Execution';
        }

        const completedSteps = [
          { id: '1', text: 'Request acknowledged & intent parsed', status: 'completed' as const, timestamp: nowTime },
          { id: '2', text: `OpenJarvis routing: ${lastTool.tool_name}`, status: 'completed' as const, timestamp: nowTime },
          {
            id: '3',
            text: `Tool execution: ${lastTool.tool_name}`,
            status: (isSuccess ? 'completed' : 'failed') as any,
            timestamp: endTime,
            detail: typeof lastTool.result === 'string' ? lastTool.result.slice(0, 80) : JSON.stringify(lastTool.arguments),
          },
          {
            id: '4',
            text: isSuccess ? 'Operation confirmed on laptop system' : `Error: ${lastTool.error || 'Failed'}`,
            status: (isSuccess ? 'completed' : 'failed') as any,
            timestamp: endTime,
          },
        ];

        // Fetch actual screenshot if screen/browser/desktop action occurred
        let shotUrl = latestScreenshotUrl;
        if (finalType === 'browser' || finalType === 'desktop' || finalType === 'app') {
          setTimeout(async () => {
            const fresh = await refreshDesktopScreenshot();
            if (fresh) {
              setActiveAction((prev) => (prev ? { ...prev, screenshotUrl: fresh } : prev));
            }
          }, 600);
        }

        setActiveAction({
          id: `act_${Date.now()}`,
          type: finalType,
          title: finalTitle,
          target: String(finalTarget),
          status: hasApproval ? 'approval_required' : isSuccess ? 'success' : 'failed',
          steps: completedSteps,
          result: lastTool.result,
          logs: toolExecs.map((t: any) => `[${t.tool_name}] -> ${t.success ? 'OK' : 'FAIL: ' + t.error}`),
          screenshotUrl: shotUrl,
        });

        setIsContextualSidebarOpen(true);
      } else if (initialAction) {
        // Conversational completion of an action
        setActiveAction((prev) =>
          prev
            ? {
                ...prev,
                status: 'success',
                steps: [
                  ...prev.steps.map((s) => ({ ...s, status: 'completed' as const })),
                  { id: '3', text: 'Action verified and completed', status: 'completed' as const, timestamp: endTime },
                ],
              }
            : null
        );
      }

      // Auto-speak reply if enabled
      if (autoSpeakEnabled && res.reply) {
        handleSpeakText(res.reply, null);
      }
    } catch (err: any) {
      if (err.name !== 'AbortError') {
        setMessages((prev) => [
          ...prev,
          {
            role: 'assistant',
            content: `⚠️ Error executing request: ${err.message}`,
            timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
          },
        ]);
        if (activeAction) {
          setActiveAction((prev) => (prev ? { ...prev, status: 'failed' } : null));
        }
      }
    } finally {
      setIsGenerating(false);
      abortControllerRef.current = null;
    }
  }

  function handleStopGeneration() {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      setIsGenerating(false);
    }
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  }

  // --- Human-In-The-Loop Approval Decision ---
  async function handleApprovalDecision(id: number, approve: boolean) {
    try {
      await req(`/approvals/${id}/decision?approve=${approve}`, { method: 'POST' });
      setPendingApprovals((prev) => prev.filter((a) => a.id !== id));

      if (cid) {
        const msgs = await req(`/conversations/${cid}/messages`).catch(() => []);
        if (Array.isArray(msgs)) setMessages(msgs);
      }

      // Update contextual sidebar if open
      if (activeAction) {
        setActiveAction((prev) =>
          prev
            ? {
                ...prev,
                status: approve ? 'success' : 'failed',
                steps: [
                  ...prev.steps,
                  {
                    id: `appr_${Date.now()}`,
                    text: approve ? 'Action explicitly approved by user & executed' : 'Action explicitly denied by user',
                    status: approve ? 'completed' : 'failed',
                    timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
                  },
                ],
              }
            : null
        );
      }

      // Refresh desktop screenshot
      setTimeout(refreshDesktopScreenshot, 1000);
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

  // Add API Key Slot
  async function handleAddKey() {
    if (!newKeyVal.trim()) return;
    try {
      await req('/providers/credentials', {
        method: 'POST',
        body: JSON.stringify({
          provider: newKeyProvider,
          name: newKeyName.trim() || `${newKeyProvider} slot`,
          api_key: newKeyVal.trim(),
        }),
      });
      setNewKeyVal('');
      setNewKeyName('');
      const creds = await req('/providers/credentials').catch(() => []);
      if (Array.isArray(creds)) setCredentials(creds);
    } catch (_) {}
  }

  // Add / Save Memory
  async function handleAddMemory() {
    if (!newMemoryInput.trim()) return;
    try {
      await req('/memories', {
        method: 'POST',
        body: JSON.stringify({ content: newMemoryInput.trim(), memory_type: 'fact' }),
      });
      setNewMemoryInput('');
      const mList = await req('/memories').catch(() => []);
      if (Array.isArray(mList)) setMemories(mList);
    } catch (_) {}
  }

  // Inspect previous tool action from message chip
  function inspectToolAction(tx: any) {
    const isBrowser = tx.tool_name.includes('browser');
    const isApp = tx.tool_name.includes('app');
    const isFile = tx.tool_name.includes('file');
    const isDesktop = tx.tool_name.includes('desktop') || tx.tool_name.includes('vision');

    setActiveAction({
      id: `inspect_${Date.now()}`,
      type: isBrowser ? 'browser' : isApp ? 'app' : isFile ? 'file' : isDesktop ? 'desktop' : 'generic',
      title: tx.tool_name,
      target: tx.arguments?.url || tx.arguments?.app || tx.arguments?.path || tx.tool_name,
      status: tx.success ? 'success' : 'failed',
      steps: [
        { id: '1', text: 'Executed by OpenJarvis Engine', status: 'completed', timestamp: 'Recorded Turn' },
        {
          id: '2',
          text: tx.success ? 'Execution confirmed on system' : `Failed: ${tx.error || 'Unknown error'}`,
          status: tx.success ? 'completed' : 'failed',
          timestamp: 'Verified',
          detail: typeof tx.result === 'string' ? tx.result.slice(0, 100) : JSON.stringify(tx.arguments),
        },
      ],
      result: tx.result,
      screenshotUrl: latestScreenshotUrl,
    });
    setIsContextualSidebarOpen(true);
  }

  // Filter conversations
  const filteredConversations = conversations.filter((c) =>
    (c.title || `Chat ${c.id}`).toLowerCase().includes(searchConvQuery.toLowerCase())
  );

  // Splash Screen until Ready
  if (!isReady) {
    return (
      <div className="splash-screen">
        <div className="splash-card">
          <div className="splash-logo">
            <Sparkles size={28} />
          </div>
          <h2 className="splash-title">LAPTOP AI</h2>
          <p className="splash-subtitle">{connectingMsg}</p>
          <div className="splash-loader">
            <div className="splash-bar" />
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="app-shell">
      {/* =========================================================================
          1. MINIMAL COLLAPSIBLE LEFT NAVIGATION SIDEBAR
          ========================================================================= */}
      <aside className={`app-sidebar ${sidebarOpen ? '' : 'collapsed'}`}>
        {/* Sidebar Header */}
        <div className="sidebar-header">
          <div className="sidebar-brand">
            <div className="brand-emblem">⚡</div>
            <div className="brand-title">LAPTOP AI</div>
            <span className="brand-badge">Auto</span>
          </div>
          <button
            className="btn-icon"
            onClick={() => setSidebarOpen(false)}
            title="Collapse Sidebar"
          >
            <PanelLeft size={16} />
          </button>
        </div>

        {/* New Chat Button */}
        <div className="new-chat-wrapper">
          <button className="btn-new-chat" onClick={startNewChat}>
            <Plus size={16} />
            <span>New Chat</span>
          </button>
        </div>

        {/* Search Conversations Box */}
        <div className="sidebar-search-box">
          <div className="sidebar-search-input-wrap">
            <Search size={13} color="#71717a" />
            <input
              type="text"
              className="sidebar-search-input"
              placeholder="Search conversations…"
              value={searchConvQuery}
              onChange={(e) => setSearchConvQuery(e.target.value)}
            />
            {searchConvQuery && (
              <button
                className="btn-icon"
                style={{ padding: 2 }}
                onClick={() => setSearchConvQuery('')}
              >
                <X size={11} />
              </button>
            )}
          </div>
        </div>

        {/* Recent Conversations List */}
        <div className="sidebar-conversations">
          <div className="conv-section-title">Recent Conversations</div>
          {filteredConversations.length === 0 ? (
            <div style={{ padding: '12px 10px', fontSize: 12, color: 'var(--text-muted)' }}>
              {searchConvQuery ? 'No matching conversations' : 'No previous conversations'}
            </div>
          ) : (
            filteredConversations.map((c) => (
              <div
                key={c.id}
                className={`conv-item ${cid === c.id ? 'active' : ''}`}
                onClick={() => selectConversation(c.id)}
              >
                <div className="conv-title">
                  <span>{c.title || `Conversation #${c.id}`}</span>
                </div>
                <button
                  className="conv-delete-btn"
                  onClick={(e) => deleteConversation(e, c.id)}
                  title="Delete Chat"
                >
                  <Trash2 size={13} />
                </button>
              </div>
            ))
          )}
        </div>

        {/* Sidebar Footer Navigation Links */}
        <div className="sidebar-footer">
          <div className="user-card">
            <div className="user-avatar">AS</div>
            <div className="user-info">
              <div className="user-name">Abubackar Siddiq S</div>
              <div className="user-role">ThinkPad Personal Assistant</div>
            </div>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
            {/* Automations Center Overlay Trigger */}
            <button
              className="btn-sidebar-action"
              onClick={() => setActiveWorkspace(activeWorkspace === 'automations' ? 'chat' : 'automations')}
              style={{
                width: '100%',
                background: activeWorkspace === 'automations' ? 'rgba(99, 102, 241, 0.15)' : undefined,
                color: activeWorkspace === 'automations' ? '#a5b4fc' : undefined,
              }}
            >
              <Layers size={13} />
              <span>{activeWorkspace === 'automations' ? 'Back to Conversation' : 'Automations Center'}</span>
            </button>

            {/* Personalization & Memories Trigger */}
            <button
              className="btn-sidebar-action"
              style={{ width: '100%' }}
              onClick={async () => {
                const mList = await req('/memories').catch(() => []);
                if (Array.isArray(mList)) setMemories(mList);
                setShowPersonalizationModal(true);
              }}
            >
              <User size={13} />
              <span>Personalization & Memories</span>
            </button>

            {/* Engine Telemetry & Traces Trigger */}
            <button
              className="btn-sidebar-action"
              style={{ width: '100%' }}
              onClick={async () => {
                const traces = await req('/jarvis/traces').catch(() => []);
                if (Array.isArray(traces)) setJarvisTraces(traces);
                setShowTelemetryModal(true);
              }}
            >
              <Cpu size={13} />
              <span>Engine & Learning Traces</span>
            </button>

            {/* Settings & API Keys Trigger */}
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

      {/* =========================================================================
          2. CENTRAL CONVERSATION INTERFACE OR WORKSPACE OVERLAY
          ========================================================================= */}
      {activeWorkspace === 'automations' ? (
        /* Full Automations Workspace with clean Back button */
        <div style={{ flex: 1, display: 'flex', flexDirection: 'column', height: '100vh', overflow: 'hidden' }}>
          <div className="workspace-overlay-header">
            <button className="btn-back-to-chat" onClick={() => setActiveWorkspace('chat')}>
              <ArrowLeft size={14} />
              <span>Back to Conversation</span>
            </button>
            <div style={{ fontSize: 13, fontWeight: 700, color: '#fff' }}>
              Automation Center · Visual Workflows & Email Assistant
            </div>
            <div style={{ width: 140 }} />
          </div>
          <div style={{ flex: 1, overflow: 'hidden' }}>
            <AutomationCenter req={req} onOpenChat={() => setActiveWorkspace('chat')} />
          </div>
        </div>
      ) : (
        /* The Central Primary Conversation Interface */
        <main className="chat-main-conversation">
          {/* Top Bar */}
          <header className="chat-topbar">
            <div className="topbar-left">
              {!sidebarOpen && (
                <button
                  className="btn-icon"
                  onClick={() => setSidebarOpen(true)}
                  title="Expand Sidebar"
                >
                  <PanelLeft size={16} />
                </button>
              )}
              <div className="topbar-model-badge">
                <Sparkles size={13} color="#818cf8" />
                <span>LAPTOP AI · Multi-Key Failover</span>
              </div>
            </div>

            <div className="topbar-right">
              {/* Auto-Speak Toggle */}
              <button
                className={`btn-auto-speak-toggle ${autoSpeakEnabled ? 'active' : ''}`}
                onClick={toggleAutoSpeak}
                title={autoSpeakEnabled ? 'Auto-Speak Active: Click to Disable' : 'Enable Auto-Speak (Tamil & English)'}
              >
                <Volume2 size={13} />
                <span>Auto-Speak {autoSpeakEnabled ? 'ON' : 'OFF'}</span>
              </button>

              {/* Contextual Action Inspector Toggle */}
              <button
                className={`btn-inspector-toggle ${isContextualSidebarOpen ? 'active' : ''} ${
                  activeAction ? 'has-action' : ''
                }`}
                onClick={() => setIsContextualSidebarOpen(!isContextualSidebarOpen)}
                title={isContextualSidebarOpen ? 'Hide Action Panel' : 'Inspect Recent Action'}
              >
                <Monitor size={13} />
                <span>Action Inspector</span>
                {activeAction && <span style={{ width: 6, height: 6, borderRadius: '50%', background: '#34d399' }} />}
              </button>

              {/* Emergency Stop Button */}
              <button
                className={`btn-emergency-top ${emergencyActive ? 'active' : ''}`}
                onClick={toggleEmergencyStop}
                title="Emergency Pause for all desktop operations"
              >
                <AlertTriangle size={13} />
                <span>{emergencyActive ? 'RESUME ENGINE' : 'EMERGENCY STOP'}</span>
              </button>
            </div>
          </header>

          {/* Central Scrollable Conversation Stream */}
          <div className="chat-stream">
            <div className="chat-inner">
              {messages.length === 0 ? (
                /* Welcome Hero Screen */
                <div className="chat-hero">
                  <div className="hero-emblem">
                    <Sparkles size={28} />
                  </div>
                  <h1 className="hero-title">How can I assist you on your laptop, Abubackar?</h1>
                  <p className="hero-subtitle">
                    Autonomous desktop AI agent. I can launch websites in your desktop browser, control applications,
                    summarize documents, extract data, and execute Python tasks.
                  </p>

                  <div className="prompt-suggestions-grid">
                    <div
                      className="prompt-card"
                      onClick={() => {
                        setInputText('Open https://abubackar.vercel.app in my desktop browser');
                        textareaRef.current?.focus();
                      }}
                    >
                      <div className="prompt-card-title">
                        <Globe size={15} color="#818cf8" />
                        <span>Open My Portfolio Website</span>
                      </div>
                      <div className="prompt-card-desc">Launch abubackar.vercel.app directly on your desktop screen.</div>
                    </div>

                    <div
                      className="prompt-card"
                      onClick={() => {
                        setInputText('My resume is in the Downloads folder. Read it and summarize my skills, college, and CGPA.');
                        textareaRef.current?.focus();
                      }}
                    >
                      <div className="prompt-card-title">
                        <FileText size={15} color="#34d399" />
                        <span>Summarize Resume in Downloads</span>
                      </div>
                      <div className="prompt-card-desc">Extract verified credentials and details from local document.</div>
                    </div>

                    <div
                      className="prompt-card"
                      onClick={() => {
                        setInputText('What is currently visible on my desktop screen? Inspect and summarize.');
                        textareaRef.current?.focus();
                      }}
                    >
                      <div className="prompt-card-title">
                        <Eye size={15} color="#f472b6" />
                        <span>Inspect Active Window & OCR</span>
                      </div>
                      <div className="prompt-card-desc">Capture telemetry and read visible text on active screen.</div>
                    </div>

                    <div
                      className="prompt-card"
                      onClick={() => {
                        setInputText('Run a Python CodeAct calculation to compute factorials from 1 to 10.');
                        textareaRef.current?.focus();
                      }}
                    >
                      <div className="prompt-card-title">
                        <Terminal size={15} color="#fbbf24" />
                        <span>Execute Python CodeAct</span>
                      </div>
                      <div className="prompt-card-desc">Execute safe 1-turn computation in local sandbox.</div>
                    </div>
                  </div>
                </div>
              ) : (
                /* Message Stream */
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
                      {m.role === 'user' ? (
                        m.content
                      ) : (
                        <>
                          {renderMarkdown(m.content)}

                          {/* In-Chat Tool Badges for Executed Desktop Actions */}
                          {m.tool_executions && m.tool_executions.length > 0 && (
                            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginTop: 8 }}>
                              {m.tool_executions.map((tx: any, tIdx: number) => (
                                <button
                                  key={tIdx}
                                  className={`in-chat-tool-chip ${tx.success ? 'success' : 'error'}`}
                                  onClick={() => inspectToolAction(tx)}
                                  title="Click to view live execution details in Action Inspector"
                                >
                                  <Zap size={11} />
                                  <span>
                                    {tx.tool_name.replace('native.', '').replace('desktop.', '')}:{' '}
                                    {tx.arguments?.url || tx.arguments?.app || tx.arguments?.path || (tx.success ? 'Success' : 'Failed')}
                                  </span>
                                </button>
                              ))}
                            </div>
                          )}

                          {/* Action Footer (Listen, Copy, Timestamp) */}
                          <div className="assistant-action-bar">
                            <button
                              className={`btn-tts-speak ${playingMessageIdx === idx ? 'playing' : ''}`}
                              onClick={() => handleSpeakText(m.content, idx)}
                              title={playingMessageIdx === idx ? 'Stop Speech' : 'Listen with Neural Voice (Tamil & English)'}
                            >
                              {playingMessageIdx === idx ? (
                                <>
                                  <VolumeX size={12} color="#f43f5e" />
                                  <span className="tts-pulse-bars">
                                    <span className="bar bar-1"></span>
                                    <span className="bar bar-2"></span>
                                    <span className="bar bar-3"></span>
                                  </span>
                                  <span>Playing…</span>
                                </>
                              ) : (
                                <>
                                  <Volume2 size={12} />
                                  <span>Listen</span>
                                </>
                              )}
                            </button>
                            {/[\u0B80-\u0BFF]/.test(m.content) && (
                              <span className="badge-lang-tamil" title="Native Tamil Voice Active">
                                தமிழ்
                              </span>
                            )}
                            <button
                              className="btn-tts-copy"
                              onClick={() => navigator.clipboard.writeText(m.content)}
                              title="Copy response"
                            >
                              <Copy size={12} />
                            </button>
                            {m.timestamp && (
                              <span style={{ fontSize: 10, color: '#71717a', marginLeft: 'auto' }}>
                                {m.timestamp}
                              </span>
                            )}
                          </div>
                        </>
                      )}
                    </div>
                  </div>
                ))
              )}

              {/* In-Chat Action Approval Cards */}
              {pendingApprovals.map((a) => (
                <div key={a.id} className="in-chat-approval-box">
                  <div className="in-chat-approval-header">
                    <div className="in-chat-approval-title">
                      <ShieldAlert size={16} />
                      <span>Action Approval Required: {a.tool_name}</span>
                    </div>
                    <span style={{ fontSize: 10, fontWeight: 700, padding: '2px 8px', borderRadius: 4, background: '#ef4444', color: '#fff' }}>
                      {a.risk_level || 'HIGH RISK'}
                    </span>
                  </div>
                  <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                    The assistant requires your permission to execute this operation on your laptop:
                  </div>
                  {a.params && (
                    <pre style={{ margin: 0, padding: 8, background: '#070709', borderRadius: 6, fontSize: 11, color: '#a1a1aa', overflow: 'auto' }}>
                      {typeof a.params === 'string' ? a.params : JSON.stringify(a.params, null, 2)}
                    </pre>
                  )}
                  <div className="approval-btn-row">
                    <button className="btn-approve-confirm" onClick={() => handleApprovalDecision(a.id, true)}>
                      <Check size={13} />
                      <span>Approve & Execute</span>
                    </button>
                    <button className="btn-deny-confirm" onClick={() => handleApprovalDecision(a.id, false)}>
                      <X size={13} />
                      <span>Deny Action</span>
                    </button>
                  </div>
                </div>
              ))}

              {/* Generating / Thinking Indicator */}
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
                    <span>Thinking & coordinating desktop tools…</span>
                  </div>
                </div>
              )}

              <div ref={chatBottomRef} />
            </div>
          </div>

          {/* =========================================================================
              3. FIXED BOTTOM MESSAGE COMPOSER
              ========================================================================= */}
          <div className="chat-composer-fixed-wrap">
            <div className="composer-box-inner">
              <button
                className="btn-composer-attach"
                onClick={() => fileInputRef.current?.click()}
                title="Attach local file or document"
              >
                <Paperclip size={16} />
              </button>
              <input
                ref={fileInputRef}
                type="file"
                style={{ display: 'none' }}
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  if (file) {
                    setInputText((prev) => `${prev} [Attachment: ${file.name}] `);
                  }
                }}
              />

              <textarea
                ref={textareaRef}
                rows={1}
                className="composer-textarea-chat"
                placeholder="Ask LAPTOP AI or command your laptop… (e.g. 'Open https://ankergames.net/ in my desktop browser')"
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                onKeyDown={handleKeyDown}
              />

              <div className="composer-actions-right">
                {isGenerating ? (
                  <button
                    className="btn-composer-stop"
                    onClick={handleStopGeneration}
                    title="Stop Generating"
                  >
                    <Square size={14} fill="currentColor" />
                  </button>
                ) : (
                  <button
                    className="btn-composer-send"
                    onClick={handleSend}
                    disabled={!inputText.trim()}
                    title="Send message (Enter)"
                  >
                    <ArrowUp size={18} strokeWidth={2.5} />
                  </button>
                )}
              </div>
            </div>
            <div className="composer-subtext">
              LAPTOP AI · Autonomous Computer Assistant · Enter to send · Shift + Enter for new line
            </div>
          </div>
        </main>
      )}

      {/* =========================================================================
          4. CONTEXTUAL ACTION SIDEBAR (Appears ONLY when an action occurs)
          ========================================================================= */}
      {isContextualSidebarOpen && activeAction && (
        <aside className="contextual-action-sidebar">
          {/* Contextual Header */}
          <div className="contextual-sidebar-header">
            <div className="contextual-header-title">
              {activeAction.type === 'browser' && <Globe size={16} color="#38bdf8" />}
              {activeAction.type === 'app' && <Monitor size={16} color="#818cf8" />}
              {activeAction.type === 'file' && <FileText size={16} color="#34d399" />}
              {activeAction.type === 'desktop' && <Eye size={16} color="#f472b6" />}
              {activeAction.type === 'codeact' && <Terminal size={16} color="#fbbf24" />}
              {activeAction.type === 'generic' && <Zap size={16} color="#818cf8" />}
              <span>{activeAction.title}</span>
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <span className={`contextual-status-pill ${activeAction.status}`}>
                {activeAction.status.replace('_', ' ')}
              </span>
              <button
                className="btn-icon"
                onClick={() => setIsContextualSidebarOpen(false)}
                title="Close Action Inspector"
              >
                <X size={15} />
              </button>
            </div>
          </div>

          {/* Contextual Body */}
          <div className="contextual-sidebar-body">
            {/* Target Card */}
            {activeAction.target && (
              <div className="contextual-target-card">
                <div className="target-badge-row">
                  <span className="target-type-pill">
                    {activeAction.type === 'browser' && <Globe size={11} />}
                    {activeAction.type === 'app' && <Monitor size={11} />}
                    {activeAction.type === 'file' && <FileText size={11} />}
                    {activeAction.type.toUpperCase()} TARGET
                  </span>
                  {activeAction.status === 'success' && (
                    <span style={{ fontSize: 11, color: '#34d399', fontWeight: 600 }}>Active / Verified</span>
                  )}
                </div>
                <div className="target-name-main">{activeAction.target}</div>
                {activeAction.type === 'browser' && activeAction.target.startsWith('http') && (
                  <a
                    href={activeAction.target}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="target-url-link"
                  >
                    <span>Open in new tab</span>
                    <ExternalLink size={12} />
                  </a>
                )}
              </div>
            )}

            {/* Live Execution Timeline */}
            <div>
              <div style={{ fontSize: 11, fontWeight: 700, textTransform: 'uppercase', color: '#71717a', marginBottom: 10 }}>
                Live Execution Progress
              </div>
              <div className="contextual-timeline">
                {activeAction.steps.map((step) => (
                  <div key={step.id} className="timeline-step-item">
                    <div className={`timeline-marker ${step.status}`}>
                      {step.status === 'completed' && <Check size={10} strokeWidth={3} />}
                      {step.status === 'active' && <span style={{ width: 6, height: 6, borderRadius: '50%', background: '#fff' }} />}
                      {step.status === 'failed' && <X size={10} strokeWidth={3} />}
                    </div>
                    <div className="timeline-content">
                      <div className="timeline-text">{step.text}</div>
                      <div className="timeline-time">{step.timestamp}</div>
                      {step.detail && <div className="timeline-detail">{step.detail}</div>}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Live Desktop Screen Capture Preview (if available) */}
            {activeAction.screenshotUrl && (
              <div>
                <div style={{ fontSize: 11, fontWeight: 700, textTransform: 'uppercase', color: '#71717a', marginBottom: 8, display: 'flex', justifyContent: 'space-between' }}>
                  <span>Verified Screen Context</span>
                  <button
                    className="btn-icon"
                    style={{ padding: 0 }}
                    onClick={() => setZoomedScreenshot(activeAction.screenshotUrl || null)}
                    title="Zoom screenshot"
                  >
                    <Maximize2 size={12} />
                  </button>
                </div>
                <div
                  className="contextual-screen-card"
                  onClick={() => setZoomedScreenshot(activeAction.screenshotUrl || null)}
                  style={{ cursor: 'pointer' }}
                >
                  <img
                    src={activeAction.screenshotUrl}
                    alt="Active Desktop Screen"
                    className="contextual-screen-img"
                  />
                  <div className="screen-card-caption">
                    <span>Live ThinkPad Display</span>
                    <span style={{ fontSize: 10, color: '#34d399' }}>Verified</span>
                  </div>
                </div>
              </div>
            )}

            {/* In-Panel Approval Gate (if pending) */}
            {activeAction.status === 'approval_required' && pendingApprovals.length > 0 && (
              <div style={{ padding: 12, background: 'rgba(245, 158, 11, 0.1)', border: '1px solid rgba(245, 158, 11, 0.3)', borderRadius: 10 }}>
                <div style={{ fontSize: 12, fontWeight: 700, color: '#fde68a', marginBottom: 6 }}>
                  Approval Required to Proceed
                </div>
                <div style={{ fontSize: 11, color: '#d4d4d8', marginBottom: 10 }}>
                  This operation modifies system state or opens external resources.
                </div>
                <div className="approval-btn-row">
                  <button
                    className="btn-approve-confirm"
                    onClick={() => handleApprovalDecision(pendingApprovals[0].id, true)}
                  >
                    <Check size={12} />
                    <span>Approve</span>
                  </button>
                  <button
                    className="btn-deny-confirm"
                    onClick={() => handleApprovalDecision(pendingApprovals[0].id, false)}
                  >
                    <X size={12} />
                    <span>Deny</span>
                  </button>
                </div>
              </div>
            )}

            {/* Raw Output Data Accordion */}
            {activeAction.result && (
              <details className="contextual-raw-details">
                <summary className="contextual-raw-summary">View Verified Tool Output</summary>
                <pre className="contextual-raw-content">
                  {typeof activeAction.result === 'string'
                    ? activeAction.result
                    : JSON.stringify(activeAction.result, null, 2)}
                </pre>
              </details>
            )}
          </div>
        </aside>
      )}

      {/* =========================================================================
          5. ZOOMED SCREENSHOT MODAL
          ========================================================================= */}
      {zoomedScreenshot && (
        <div className="modal-backdrop" onClick={() => setZoomedScreenshot(null)}>
          <div
            style={{
              maxWidth: '90vw',
              maxHeight: '90vh',
              background: '#0c0c11',
              borderRadius: 12,
              padding: 16,
              border: '1px solid var(--border-medium)',
              display: 'flex',
              flexDirection: 'column',
              gap: 12,
            }}
            onClick={(e) => e.stopPropagation()}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: 13, fontWeight: 700, color: '#fff' }}>Verified Screen Capture</span>
              <button className="btn-icon" onClick={() => setZoomedScreenshot(null)}>
                <X size={16} />
              </button>
            </div>
            <img
              src={zoomedScreenshot}
              alt="Zoomed Desktop"
              style={{ maxWidth: '100%', maxHeight: '78vh', objectFit: 'contain', borderRadius: 8 }}
            />
          </div>
        </div>
      )}

      {/* =========================================================================
          6. SETTINGS & API KEYS MODAL
          ========================================================================= */}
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
                    <select
                      className="form-select"
                      value={ttsSpeed}
                      onChange={(e) => updateTtsSpeed(parseFloat(e.target.value))}
                    >
                      <option value="0.8">0.8x (Slower & Clear)</option>
                      <option value="1.0">1.0x (Normal Default)</option>
                      <option value="1.15">1.15x (Brisk & Fast)</option>
                      <option value="1.3">1.3x (Super Fast)</option>
                    </select>
                  </div>

                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '12px 14px', background: '#09090d', borderRadius: 8, border: '1px solid rgba(255,255,255,0.08)' }}>
                    <div>
                      <div style={{ fontSize: 13, fontWeight: 600, color: '#fff' }}>Auto-Speak AI Responses</div>
                      <div style={{ fontSize: 11, color: 'var(--text-secondary)' }}>Automatically read out responses in Tamil or English</div>
                    </div>
                    <button
                      className={`btn-auto-speak-toggle ${autoSpeakEnabled ? 'active' : ''}`}
                      onClick={toggleAutoSpeak}
                    >
                      <Volume2 size={13} />
                      <span>{autoSpeakEnabled ? 'ENABLED' : 'DISABLED'}</span>
                    </button>
                  </div>

                  <div>
                    <label className="form-label" style={{ marginBottom: 6, display: 'block' }}>
                      Test Voice Audio
                    </label>
                    <div className="tts-test-btn-group">
                      <button
                        className="btn-tts-test tamil"
                        onClick={() => handleSpeakText('வணக்கம்! நான் உங்கள் லேப்டாப் AI உதவியாளர். உங்களுக்கு நான் எவ்வாறு உதவ முடியும்?', null, ttsTamilVoice)}
                        disabled={isTestingSpeech}
                      >
                        <Volume2 size={14} />
                        <span>{isTestingSpeech ? 'Speaking…' : '🔊 Test Tamil (தமிழ்)'}</span>
                      </button>
                      <button
                        className="btn-tts-test"
                        onClick={() => handleSpeakText('Hello! I am your LAPTOP AI assistant. How can I help you today?', null, ttsEnglishVoice)}
                        disabled={isTestingSpeech}
                      >
                        <Volume2 size={14} />
                        <span>{isTestingSpeech ? 'Speaking…' : '🔊 Test English'}</span>
                      </button>
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* =========================================================================
          7. PERSONALIZATION & USER DOSSIER MODAL
          ========================================================================= */}
      {showPersonalizationModal && (
        <div className="modal-backdrop" onClick={() => setShowPersonalizationModal(false)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div className="modal-title">Personalization & User Dossier</div>
              <button className="btn-icon" onClick={() => setShowPersonalizationModal(false)}>
                <X size={16} />
              </button>
            </div>

            <div className="modal-body">
              <div style={{ fontSize: 12, color: 'var(--text-secondary)', lineHeight: 1.5 }}>
                Verified facts, preferences, and background info stored persistently in your local SQLite memory.
              </div>

              <div style={{ display: 'flex', gap: 8, marginTop: 8 }}>
                <input
                  className="form-input"
                  placeholder="Add a new permanent fact or preference…"
                  value={newMemoryInput}
                  onChange={(e) => setNewMemoryInput(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && handleAddMemory()}
                />
                <button className="btn-primary" onClick={handleAddMemory}>
                  Save
                </button>
              </div>

              <div style={{ marginTop: 14 }}>
                <label className="form-label" style={{ marginBottom: 8, display: 'block' }}>
                  Persistent Memory Records ({memories.length})
                </label>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 6, maxHeight: 300, overflowY: 'auto' }}>
                  {memories.length === 0 ? (
                    <div style={{ fontSize: 12, color: 'var(--text-muted)', padding: 8 }}>No memories stored yet.</div>
                  ) : (
                    memories.map((m: any) => (
                      <div key={m.id} className="cred-card" style={{ alignItems: 'flex-start' }}>
                        <div style={{ flex: 1, fontSize: 12, color: '#e4e4e7', lineHeight: 1.4 }}>
                          {m.content}
                        </div>
                        <button
                          className="conv-delete-btn"
                          style={{ opacity: 1 }}
                          onClick={async () => {
                            await req(`/memories/${m.id}`, { method: 'DELETE' });
                            setMemories((prev) => prev.filter((x) => x.id !== m.id));
                          }}
                        >
                          <Trash2 size={12} />
                        </button>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* =========================================================================
          8. OPENJARVIS ENGINE & TRACES MODAL
          ========================================================================= */}
      {showTelemetryModal && (
        <div className="modal-backdrop" onClick={() => setShowTelemetryModal(false)}>
          <div className="modal-card" style={{ maxWidth: 640 }} onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div className="modal-title">OpenJarvis Engine & Learning Traces</div>
              <button className="btn-icon" onClick={() => setShowTelemetryModal(false)}>
                <X size={16} />
              </button>
            </div>

            <div className="modal-body">
              <div style={{ fontSize: 12, color: 'var(--text-secondary)', lineHeight: 1.5 }}>
                Local ThinkPad hardware profiling and SQLite <code>jarvis_traces</code> continuous learning ledger.
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 8, marginTop: 8 }}>
                <div style={{ padding: 10, background: '#09090d', borderRadius: 8, border: '1px solid var(--border-subtle)' }}>
                  <div style={{ fontSize: 10, color: 'var(--text-muted)' }}>HOST HARDWARE</div>
                  <div style={{ fontSize: 13, fontWeight: 700, color: '#fff', marginTop: 4 }}>Intel i5-6300U</div>
                  <div style={{ fontSize: 11, color: '#a1a1aa' }}>8GB RAM · 4 Cores</div>
                </div>
                <div style={{ padding: 10, background: '#09090d', borderRadius: 8, border: '1px solid var(--border-subtle)' }}>
                  <div style={{ fontSize: 10, color: 'var(--text-muted)' }}>LEARNING LEDGER</div>
                  <div style={{ fontSize: 13, fontWeight: 700, color: '#34d399', marginTop: 4 }}>
                    {jarvisTraces.length} Traces
                  </div>
                  <div style={{ fontSize: 11, color: '#a1a1aa' }}>Few-Shot Injected</div>
                </div>
                <div style={{ padding: 10, background: '#09090d', borderRadius: 8, border: '1px solid var(--border-subtle)' }}>
                  <div style={{ fontSize: 10, color: 'var(--text-muted)' }}>ROUTING TIERS</div>
                  <div style={{ fontSize: 13, fontWeight: 700, color: '#818cf8', marginTop: 4 }}>Tiers 1, 2, 3</div>
                  <div style={{ fontSize: 11, color: '#a1a1aa' }}>Memory, Desktop, Code</div>
                </div>
              </div>

              <div style={{ marginTop: 14 }}>
                <label className="form-label" style={{ marginBottom: 8, display: 'block' }}>
                  Recent Execution Traces
                </label>
                <div style={{ maxHeight: 250, overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: 6 }}>
                  {jarvisTraces.length === 0 ? (
                    <div style={{ fontSize: 12, color: 'var(--text-muted)', padding: 8 }}>No execution traces recorded yet.</div>
                  ) : (
                    jarvisTraces.slice(0, 10).map((t: any) => (
                      <div key={t.id} style={{ padding: 8, background: '#07070a', borderRadius: 6, border: '1px solid rgba(255,255,255,0.05)', fontSize: 11 }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', color: '#a5b4fc', fontWeight: 600 }}>
                          <span>{t.tier || 'Tier 2'} · {t.tools_called || 'Tool Execution'}</span>
                          <span style={{ color: t.success ? '#34d399' : '#f87171' }}>{t.success ? 'Success' : 'Failed'}</span>
                        </div>
                        <div style={{ color: '#d4d4d8', marginTop: 4 }}>{t.user_request}</div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
