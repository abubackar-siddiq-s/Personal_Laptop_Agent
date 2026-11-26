import React, { useState, useEffect, useCallback } from 'react';
import {
  ReactFlow,
  Controls,
  Background,
  useNodesState,
  useEdgesState,
  addEdge,
  Connection,
  Edge,
  Node,
  BackgroundVariant,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import {
  Zap,
  Play,
  Pause,
  RefreshCw,
  Plus,
  Trash2,
  Copy,
  Clock,
  CheckCircle,
  XCircle,
  AlertTriangle,
  FolderSync,
  Mail,
  Send,
  FileText,
  Terminal,
  TrendingUp,
  GraduationCap,
  Sparkles,
  Download,
  Upload,
  ShieldCheck,
  ShieldAlert,
  Sliders,
  ExternalLink,
  ChevronRight,
  Sun,
  LayoutGrid,
} from 'lucide-react';

interface AutomationCenterProps {
  req: (path: string, init?: RequestInit) => Promise<any>;
  onOpenChat: () => void;
}

export default function AutomationCenter({ req, onOpenChat }: AutomationCenterProps) {
  // Navigation Sub-tab
  const [subTab, setSubTab] = useState<
    'overview' | 'builder' | 'email' | 'windows_files' | 'productivity' | 'history' | 'integrations' | 'templates'
  >('overview');

  // Overview Stats & Telemetry
  const [stats, setStats] = useState<any>(null);
  const [workflows, setWorkflows] = useState<any[]>([]);
  const [executions, setExecutions] = useState<any[]>([]);
  const [approvals, setApprovals] = useState<any[]>([]);
  const [templates, setTemplates] = useState<any[]>([]);
  const [integrations, setIntegrations] = useState<any[]>([]);
  const [emails, setEmails] = useState<any[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [feedback, setFeedback] = useState<string | null>(null);

  // Workflow Builder State
  const [activeWorkflowId, setActiveWorkflowId] = useState<string | null>(null);
  const [workflowName, setWorkflowName] = useState<string>('My Custom Automation');
  const [workflowDesc, setWorkflowDesc] = useState<string>('Automated desktop & AI workflow');
  const [workflowCat, setWorkflowCat] = useState<string>('general');
  const [nodes, setNodes, onNodesChange] = useNodesState<Node>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);

  // Email Assistant Composer State
  const [selectedEmail, setSelectedEmail] = useState<any>(null);
  const [replyDraftText, setReplyDraftText] = useState<string>('');
  const [replyGenerating, setReplyGenerating] = useState<boolean>(false);

  // 1. Load Data
  const loadAllData = useCallback(async () => {
    try {
      setLoading(true);
      const [sRes, wRes, eRes, aRes, tRes, iRes, emRes] = await Promise.all([
        req('/v1/stats').catch(() => null),
        req('/v1/automations').catch(() => []),
        req('/v1/executions?limit=15').catch(() => []),
        req('/v1/approvals').catch(() => []),
        req('/v1/templates').catch(() => []),
        req('/v1/integrations').catch(() => []),
        req('/v1/integrations/gmail/emails?limit=5').catch(() => []),
      ]);
      if (sRes) setStats(sRes);
      if (Array.isArray(wRes)) setWorkflows(wRes);
      if (Array.isArray(eRes)) setExecutions(eRes);
      if (Array.isArray(aRes)) setApprovals(aRes);
      if (Array.isArray(tRes)) setTemplates(tRes);
      if (Array.isArray(iRes)) setIntegrations(iRes);
      if (Array.isArray(emRes)) {
        setEmails(emRes);
        if (emRes.length > 0 && !selectedEmail) {
          setSelectedEmail(emRes[0]);
        }
      }
    } catch (_) {
    } finally {
      setLoading(false);
    }
  }, [req, selectedEmail]);

  useEffect(() => {
    loadAllData();
  }, [loadAllData]);

  const onConnect = useCallback(
    (params: Connection) => setEdges((eds) => addEdge(params, eds)),
    []
  );

  // Add Node from Palette
  const addNodeToCanvas = (type: string, label: string, config: any = {}) => {
    const newNode: Node = {
      id: `node_${Date.now()}_${Math.floor(Math.random() * 1000)}`,
      type: 'default',
      position: { x: 150 + nodes.length * 40, y: 120 + (nodes.length % 3) * 60 },
      data: { label: `${type.toUpperCase()}: ${label}`, config, nodeType: type },
      style: {
        background: type === 'trigger' ? '#042f2e' : type === 'condition' ? '#311042' : type === 'ai' ? '#17153b' : '#1c1917',
        color: '#fff',
        border: `1px solid ${type === 'trigger' ? '#10b981' : type === 'condition' ? '#c084fc' : type === 'ai' ? '#818cf8' : '#f59e0b'}`,
        borderRadius: 8,
        padding: '10px 14px',
        fontSize: 12,
        fontWeight: 600,
      },
    };
    setNodes((nds) => [...nds, newNode]);
  };

  // Run Workflow Now
  const handleRunWorkflow = async (id: string) => {
    try {
      setFeedback('Launching workflow execution…');
      const res = await req(`/v1/automations/${id}/run`, { method: 'POST' });
      setFeedback(`Workflow started (ID: ${res.execution_id})`);
      setTimeout(() => setFeedback(null), 3000);
      loadAllData();
    } catch (e: any) {
      alert(`Run failed: ${e.message}`);
    }
  };

  // Save Current Workflow
  const handleSaveWorkflow = async () => {
    try {
      if (activeWorkflowId) {
        await req(`/v1/automations/${activeWorkflowId}`, {
          method: 'PUT',
          body: JSON.stringify({
            name: workflowName,
            description: workflowDesc,
            category: workflowCat,
            nodes: nodes.map((n) => ({
              id: n.id,
              type: (n.data as any)?.nodeType || 'action',
              label: (n.data as any)?.label || n.id,
              config: (n.data as any)?.config || {},
              position: n.position,
            })),
            edges: edges.map((e) => ({
              id: e.id,
              source: e.source,
              target: e.target,
              label: e.label as string,
            })),
          }),
        });
        setFeedback('Workflow saved successfully!');
      } else {
        const res = await req('/v1/automations', {
          method: 'POST',
          body: JSON.stringify({
            name: workflowName,
            description: workflowDesc,
            category: workflowCat,
            trigger_type: 'manual',
            nodes: nodes.map((n) => ({
              id: n.id,
              type: (n.data as any)?.nodeType || 'action',
              label: (n.data as any)?.label || n.id,
              config: (n.data as any)?.config || {},
              position: n.position,
            })),
            edges: edges.map((e) => ({
              id: e.id,
              source: e.source,
              target: e.target,
              label: e.label as string,
            })),
          }),
        });
        setActiveWorkflowId(res.id);
        setFeedback('Workflow created successfully!');
      }
      setTimeout(() => setFeedback(null), 3000);
      loadAllData();
    } catch (e: any) {
      alert(`Save failed: ${e.message}`);
    }
  };

  // Instantiate from Template
  const handleInstantiateTemplate = async (templateId: string) => {
    try {
      setFeedback('Creating automation from template…');
      const res = await req(`/v1/templates/${templateId}/instantiate`, { method: 'POST' });
      setFeedback(`Workflow created from template: ${res.name}!`);
      setTimeout(() => setFeedback(null), 3000);
      loadAllData();
      setSubTab('overview');
    } catch (e: any) {
      alert(`Instantiate failed: ${e.message}`);
    }
  };

  // Resolve In-Workflow Approval
  const handleDecideApproval = async (approvalId: string, decision: 'approved' | 'denied') => {
    try {
      await req(`/v1/approvals/${approvalId}`, {
        method: 'POST',
        body: JSON.stringify({ decision, decision_by: 'Abubackar Siddiq S' }),
      });
      loadAllData();
    } catch (e: any) {
      alert(`Approval error: ${e.message}`);
    }
  };

  // AI Reply Generator in Email Assistant
  const handleGenerateAiEmailReply = async () => {
    if (!selectedEmail) return;
    try {
      setReplyGenerating(true);
      const res = await req('/chat', {
        method: 'POST',
        body: JSON.stringify({
          message: `Generate a polite, concise, professional reply draft to this email from ${selectedEmail.sender_name} (${selectedEmail.sender}) with subject "${selectedEmail.subject}":\n\n"${selectedEmail.body}"\n\nSign off as Abubackar Siddiq S, Kongu Engineering College.`,
        }),
      });
      if (res?.message?.content) {
        setReplyDraftText(res.message.content.replace(/\s*\*\(\s*⚡\s*Switched to .*?\)\*\s*$/gi, '').trim());
      }
    } catch (e: any) {
      setReplyDraftText('Thank you for the update. I have reviewed the requirements and will proceed accordingly.\n\nBest regards,\nAbubackar Siddiq S');
    } finally {
      setReplyGenerating(false);
    }
  };

  // Save Gmail Draft
  const handleSaveEmailDraft = async () => {
    if (!selectedEmail || !replyDraftText.trim()) return;
    try {
      setFeedback('Saving draft to Gmail (draft-only mode)…');
      await req('/v1/automations', {
        method: 'POST',
        body: JSON.stringify({
          name: `Draft Reply: ${selectedEmail.subject}`,
          category: 'email',
          trigger_type: 'manual',
          nodes: [
            { id: 'n1', type: 'trigger', label: 'Manual Draft Send', position: { x: 100, y: 100 } },
            { id: 'n2', type: 'action', label: 'Save Draft', config: { action: 'create_email_draft', to: selectedEmail.sender, subject: `Re: ${selectedEmail.subject}`, body: replyDraftText }, position: { x: 300, y: 100 } },
          ],
          edges: [{ id: 'e1', source: 'n1', target: 'n2' }],
        }),
      });
      setFeedback('Gmail Draft created successfully! (Visible in your drafts)');
      setTimeout(() => setFeedback(null), 4000);
    } catch (e: any) {
      alert(`Draft error: ${e.message}`);
    }
  };

  return (
    <div className="cockpit-scroll-view">
      <div className="cockpit-content-wrap">
        {/* Header Row */}
        <div className="section-header-row">
          <div>
            <div className="openjarvis-badge" style={{ background: 'rgba(16, 185, 129, 0.12)', borderColor: 'rgba(16, 185, 129, 0.3)', color: '#6ee7b7' }}>
              <Zap size={14} color="#10b981" />
              <span>AUTOMATION CENTER · THINKPAD WORKSTATION</span>
            </div>
            <h2 className="view-title" style={{ marginTop: 6 }}>
              Visual Workflows, Email, Windows & Personal Automations
            </h2>
            <p className="view-desc">
              Centralized orchestration engine for desktop actions, Gmail drafts, file organization, study deadlines, and developer tasks with OpenJarvis AI routing.
            </p>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            {feedback && (
              <span style={{ fontSize: 12, color: '#10b981', fontWeight: 600 }}>
                {feedback}
              </span>
            )}
            <button className="btn-primary" onClick={loadAllData} disabled={loading}>
              <RefreshCw size={14} className={loading ? 'spin' : ''} />
              <span>Refresh Center</span>
            </button>
          </div>
        </div>

        {/* Sub-Navigation Navigation Pills */}
        <div className="automation-nav-pills">
          <button className={`auto-tab-btn ${subTab === 'overview' ? 'active' : ''}`} onClick={() => setSubTab('overview')}>
            <Sliders size={13} />
            <span>Overview & Workflows</span>
          </button>
          <button className={`auto-tab-btn ${subTab === 'builder' ? 'active' : ''}`} onClick={() => setSubTab('builder')}>
            <Zap size={13} />
            <span>Workflow Builder (React Flow)</span>
          </button>
          <button className={`auto-tab-btn ${subTab === 'email' ? 'active' : ''}`} onClick={() => setSubTab('email')}>
            <Mail size={13} />
            <span>Email Assistant (Gmail)</span>
          </button>
          <button className={`auto-tab-btn ${subTab === 'windows_files' ? 'active' : ''}`} onClick={() => setSubTab('windows_files')}>
            <FolderSync size={13} />
            <span>Windows & Files</span>
          </button>
          <button className={`auto-tab-btn ${subTab === 'productivity' ? 'active' : ''}`} onClick={() => setSubTab('productivity')}>
            <GraduationCap size={13} />
            <span>Productivity & Dev</span>
          </button>
          <button className={`auto-tab-btn ${subTab === 'history' ? 'active' : ''}`} onClick={() => setSubTab('history')}>
            <Clock size={13} />
            <span>Execution History ({executions.length})</span>
          </button>
          <button className={`auto-tab-btn ${subTab === 'integrations' ? 'active' : ''}`} onClick={() => setSubTab('integrations')}>
            <ShieldCheck size={13} />
            <span>Integrations ({integrations.length})</span>
          </button>
          <button className={`auto-tab-btn ${subTab === 'templates' ? 'active' : ''}`} onClick={() => setSubTab('templates')}>
            <Sparkles size={13} />
            <span>Pre-built Templates ({templates.length})</span>
          </button>
        </div>

        {/* ======================= TAB 1: OVERVIEW ======================= */}
        {subTab === 'overview' && (
          <div style={{ marginTop: 20 }}>
            {/* 4 Stat Cards */}
            <div className="jarvis-metrics-grid">
              <div className="jarvis-metric-card">
                <div className="jarvis-metric-top">
                  <span className="jarvis-metric-label">Active Automations</span>
                  <Zap size={16} color="#10b981" />
                </div>
                <div className="jarvis-metric-val" style={{ color: '#10b981' }}>
                  {stats?.active_workflows ?? workflows.length}
                  <span className="jarvis-metric-unit"> / {stats?.total_workflows ?? workflows.length}</span>
                </div>
                <div className="jarvis-metric-hint">Persistent SQLite workflows</div>
              </div>

              <div className="jarvis-metric-card">
                <div className="jarvis-metric-top">
                  <span className="jarvis-metric-label">Total Executions</span>
                  <Clock size={16} color="#38bdf8" />
                </div>
                <div className="jarvis-metric-val" style={{ color: '#38bdf8' }}>
                  {stats?.total_executions ?? executions.length}
                </div>
                <div className="jarvis-metric-hint">
                  {stats?.successful_executions ?? 0} successful · {stats?.failed_executions ?? 0} failed
                </div>
              </div>

              <div className="jarvis-metric-card">
                <div className="jarvis-metric-top">
                  <span className="jarvis-metric-label">Time Saved</span>
                  <Sparkles size={16} color="#eab308" />
                </div>
                <div className="jarvis-metric-val" style={{ color: '#eab308' }}>
                  {stats?.time_saved_hours ?? 0}
                  <span className="jarvis-metric-unit"> hrs</span>
                </div>
                <div className="jarvis-metric-hint">Autonomous task offloading</div>
              </div>

              <div className="jarvis-metric-card">
                <div className="jarvis-metric-top">
                  <span className="jarvis-metric-label">Pending Approvals</span>
                  <ShieldAlert size={16} color="#f43f5e" />
                </div>
                <div className="jarvis-metric-val" style={{ color: approvals.length > 0 ? '#f43f5e' : '#a1a1aa' }}>
                  {approvals.length}
                </div>
                <div className="jarvis-metric-hint">Human-in-the-loop protection</div>
              </div>
            </div>

            {/* Pending Approvals Notice Banner if any */}
            {approvals.length > 0 && (
              <div className="panel-box" style={{ marginTop: 20, borderColor: '#f43f5e' }}>
                <div className="panel-box-header" style={{ background: 'rgba(244, 63, 94, 0.08)' }}>
                  <div className="panel-box-title" style={{ color: '#f43f5e' }}>
                    <ShieldAlert size={16} />
                    <span>Action Approvals Pending Confirmation ({approvals.length})</span>
                  </div>
                </div>
                <div style={{ padding: '16px 20px' }}>
                  {approvals.map((a) => (
                    <div key={a.id} className="approval-card" style={{ margin: 0, marginBottom: 10 }}>
                      <div className="approval-header">
                        <div className="approval-title">
                          <span>{a.description}</span>
                        </div>
                        <span className={`risk-pill risk-${a.risk_level || 'high'}`}>
                          {a.risk_level?.toUpperCase() || 'HIGH RISK'}
                        </span>
                      </div>
                      <div className="approval-desc">Target: <code>{a.target}</code> · Action: <code>{a.action_type}</code></div>
                      <div className="approval-actions" style={{ marginTop: 10 }}>
                        <button className="btn-approve" onClick={() => handleDecideApproval(a.id, 'approved')}>
                          <CheckCircle size={14} /> Approve & Continue
                        </button>
                        <button className="btn-deny" onClick={() => handleDecideApproval(a.id, 'denied')}>
                          <XCircle size={14} /> Deny
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Workflow Cards Grid */}
            <div className="section-header-row" style={{ marginTop: 28 }}>
              <div>
                <h3 className="section-title">Configured Workflows ({workflows.length})</h3>
                <p className="view-desc">Automations active on your local ThinkPad</p>
              </div>
              <button
                className="btn-primary"
                onClick={() => {
                  setActiveWorkflowId(null);
                  setWorkflowName('New Workflow');
                  setWorkflowDesc('Created via Visual Builder');
                  setNodes([
                    { id: '1', type: 'default', position: { x: 100, y: 100 }, data: { label: 'TRIGGER: Manual Start', nodeType: 'trigger' }, style: { background: '#042f2e', color: '#fff', border: '1px solid #10b981', borderRadius: 8, padding: '10px 14px' } },
                    { id: '2', type: 'default', position: { x: 380, y: 100 }, data: { label: 'ACTION: Collect Telemetry', nodeType: 'action' }, style: { background: '#1c1917', color: '#fff', border: '1px solid #f59e0b', borderRadius: 8, padding: '10px 14px' } },
                  ]);
                  setEdges([{ id: 'e1-2', source: '1', target: '2' }]);
                  setSubTab('builder');
                }}
              >
                <Plus size={14} />
                <span>Create Automation</span>
              </button>
            </div>

            <div className="workflows-cards-grid">
              {workflows.map((wf) => (
                <div key={wf.id} className="workflow-card">
                  <div className="workflow-card-top">
                    <span className="workflow-cat-badge">{wf.category.toUpperCase()}</span>
                    <span className={`status-badge ${wf.enabled ? 'status-ok' : 'status-warn'}`}>
                      {wf.enabled ? 'ACTIVE' : 'DISABLED'}
                    </span>
                  </div>
                  <div className="workflow-card-name">{wf.name}</div>
                  <div className="workflow-card-desc">{wf.description || 'No description provided'}</div>

                  <div className="workflow-card-meta">
                    <span>Runs: {wf.total_runs || 0}</span>
                    <span>•</span>
                    <span>Last: {wf.last_run_at ? wf.last_run_at.split(' ')[1] : 'Never'}</span>
                  </div>

                  <div className="workflow-card-actions">
                    <button className="btn-table-action" onClick={() => handleRunWorkflow(wf.id)}>
                      <Play size={12} />
                      <span>Run Now</span>
                    </button>
                    <button
                      className="btn-ghost-sm"
                      onClick={() => {
                        setActiveWorkflowId(wf.id);
                        setWorkflowName(wf.name);
                        setWorkflowDesc(wf.description);
                        setWorkflowCat(wf.category);
                        setNodes(
                          (wf.nodes || []).map((n: any) => ({
                            id: n.id,
                            type: 'default',
                            position: n.position || { x: 100, y: 100 },
                            data: { label: n.label, nodeType: n.type, config: n.config },
                            style: {
                              background: n.type === 'trigger' ? '#042f2e' : n.type === 'condition' ? '#311042' : n.type === 'ai' ? '#17153b' : '#1c1917',
                              color: '#fff',
                              border: `1px solid ${n.type === 'trigger' ? '#10b981' : n.type === 'condition' ? '#c084fc' : n.type === 'ai' ? '#818cf8' : '#f59e0b'}`,
                              borderRadius: 8,
                              padding: '10px 14px',
                            },
                          }))
                        );
                        setEdges(wf.edges || []);
                        setSubTab('builder');
                      }}
                    >
                      Edit
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* ======================= TAB 2: VISUAL WORKFLOW BUILDER ======================= */}
        {subTab === 'builder' && (
          <div style={{ marginTop: 20 }}>
            {/* Builder Header & Controls */}
            <div className="builder-top-bar">
              <div className="builder-meta-inputs">
                <input
                  className="builder-title-input"
                  value={workflowName}
                  onChange={(e) => setWorkflowName(e.target.value)}
                  placeholder="Workflow Name..."
                />
                <input
                  className="builder-desc-input"
                  value={workflowDesc}
                  onChange={(e) => setWorkflowDesc(e.target.value)}
                  placeholder="Description..."
                />
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <button className="btn-primary" onClick={handleSaveWorkflow}>
                  <CheckCircle size={14} />
                  <span>Save Workflow</span>
                </button>
                {activeWorkflowId && (
                  <button className="btn-ghost-sm" onClick={() => handleRunWorkflow(activeWorkflowId)}>
                    <Play size={14} />
                    <span>Run Test</span>
                  </button>
                )}
              </div>
            </div>

            {/* Node Palette Bar */}
            <div className="node-palette-bar">
              <span className="palette-label">Add Node:</span>
              <button className="btn-palette trigger" onClick={() => addNodeToCanvas('trigger', 'New Trigger', { trigger_type: 'manual' })}>
                + Trigger Node
              </button>
              <button className="btn-palette condition" onClick={() => addNodeToCanvas('condition', 'If / Else Condition', { operator: '==', field: 'status', value: 'urgent' })}>
                + Condition Node
              </button>
              <button className="btn-palette ai" onClick={() => addNodeToCanvas('ai', 'OpenJarvis AI Task', { action: 'summarize' })}>
                + AI Reasoning Node
              </button>
              <button className="btn-palette action" onClick={() => addNodeToCanvas('action', 'Desktop / System Action', { action: 'notify', risk: 'low' })}>
                + Action Node
              </button>
            </div>

            {/* React Flow Canvas */}
            <div className="flow-canvas-container">
              <ReactFlow
                nodes={nodes}
                edges={edges}
                onNodesChange={onNodesChange}
                onEdgesChange={onEdgesChange}
                onConnect={onConnect}
                fitView
              >
                <Background color="#222" variant={BackgroundVariant.Dots} gap={16} size={1} />
                <Controls />
              </ReactFlow>
            </div>
          </div>
        )}

        {/* ======================= TAB 3: EMAIL ASSISTANT ======================= */}
        {subTab === 'email' && (
          <div style={{ marginTop: 20 }}>
            <div className="email-workspace-grid">
              {/* Email List Column */}
              <div className="email-inbox-col">
                <div className="inbox-header">
                  <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                    <Mail size={15} color="#38bdf8" />
                    <span style={{ fontWeight: 600, fontSize: 13 }}>Gmail Triage Queue</span>
                  </div>
                  <span className="jarvis-tier-pill">Mode: Draft-Only</span>
                </div>

                <div className="inbox-items-list">
                  {emails.map((m) => (
                    <div
                      key={m.id}
                      className={`email-item-card ${selectedEmail?.id === m.id ? 'active' : ''}`}
                      onClick={() => {
                        setSelectedEmail(m);
                        setReplyDraftText('');
                      }}
                    >
                      <div className="email-item-top">
                        <span className="email-sender-name">{m.sender_name}</span>
                        {m.is_urgent && <span className="urgent-tag">URGENT</span>}
                      </div>
                      <div className="email-subject-line">{m.subject}</div>
                      <div className="email-snippet-text">{m.snippet}</div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Email Detail & Draft Generator Column */}
              <div className="email-detail-col">
                {selectedEmail ? (
                  <div>
                    <div className="email-view-header">
                      <div>
                        <h3 className="email-view-subject">{selectedEmail.subject}</h3>
                        <div className="email-view-meta">
                          From: <b>{selectedEmail.sender_name}</b> ({selectedEmail.sender}) · {selectedEmail.received_at}
                        </div>
                      </div>
                      <button
                        className="btn-primary"
                        onClick={handleGenerateAiEmailReply}
                        disabled={replyGenerating}
                      >
                        <Sparkles size={14} />
                        <span>{replyGenerating ? 'Generating Reply…' : 'Generate AI Reply Draft'}</span>
                      </button>
                    </div>

                    <div className="email-body-box">
                      <pre className="email-body-text">{selectedEmail.body}</pre>
                    </div>

                    {/* AI Reply Draft Editor */}
                    <div className="reply-draft-card" style={{ marginTop: 20 }}>
                      <div className="draft-header">
                        <span style={{ fontSize: 12, fontWeight: 700, color: '#38bdf8' }}>AI-POWERED GMAIL DRAFT (APPROVAL-PROTECTED)</span>
                        <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>Never auto-sends without review</span>
                      </div>
                      <textarea
                        className="draft-textarea"
                        rows={6}
                        value={replyDraftText}
                        onChange={(e) => setReplyDraftText(e.target.value)}
                        placeholder="Click 'Generate AI Reply Draft' or write your response..."
                      />
                      <div className="draft-actions-row">
                        <button
                          className="btn-primary"
                          onClick={handleSaveEmailDraft}
                          disabled={!replyDraftText.trim()}
                        >
                          <Send size={14} />
                          <span>Save as Gmail Draft</span>
                        </button>
                      </div>
                    </div>
                  </div>
                ) : (
                  <div style={{ textAlign: 'center', padding: 40, color: 'var(--text-muted)' }}>
                    Select an email message to inspect and draft replies.
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {/* ======================= TAB 4: WINDOWS & FILE AUTOMATION ======================= */}
        {subTab === 'windows_files' && (
          <div style={{ marginTop: 20 }}>
            <div className="tools-cards-grid">
              <div className="tool-feature-card">
                <div className="feature-icon-badge" style={{ background: 'rgba(56, 189, 248, 0.1)', color: '#38bdf8' }}>
                  <FolderSync size={20} />
                </div>
                <h4 className="feature-card-title">Downloads Folder Auto-Organizer</h4>
                <p className="feature-card-desc">
                  Monitors <code>Downloads</code>, detects duplicate SHA-256 files, groups PDFs, pictures, and archives into subfolders with atomic rollback history.
                </p>
                <button
                  className="btn-primary"
                  style={{ marginTop: 12 }}
                  onClick={() => handleRunWorkflow('tpl_downloads_organizer')}
                >
                  <Play size={13} />
                  <span>Organize Downloads Now</span>
                </button>
              </div>

              <div className="tool-feature-card">
                <div className="feature-icon-badge" style={{ background: 'rgba(16, 185, 129, 0.1)', color: '#10b981' }}>
                  <TrendingUp size={20} />
                </div>
                <h4 className="feature-card-title">ThinkPad Hardware Monitor & Report</h4>
                <p className="feature-card-desc">
                  Captures CPU load, RAM utilization, logical core stats, and battery metrics, saving a system health report to your desktop.
                </p>
                <button
                  className="btn-primary"
                  style={{ marginTop: 12 }}
                  onClick={() => handleRunWorkflow('tpl_daily_briefing')}
                >
                  <Play size={13} />
                  <span>Generate System Report</span>
                </button>
              </div>

              <div className="tool-feature-card">
                <div className="feature-icon-badge" style={{ background: 'rgba(139, 92, 246, 0.1)', color: '#8b5cf6' }}>
                  <Terminal size={20} />
                </div>
                <h4 className="feature-card-title">Desktop Quick Application Launcher</h4>
                <p className="feature-card-desc">
                  Launch allowlisted native Windows applications directly on your desktop (Chrome, VS Code, Notepad, Calculator, Explorer).
                </p>
                <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginTop: 12 }}>
                  <button className="btn-context-chip" onClick={() => req('/desktop/action', { method: 'POST', body: JSON.stringify({ action_type: 'launch', params: { app_name: 'notepad' } }) })}>Notepad</button>
                  <button className="btn-context-chip" onClick={() => req('/desktop/action', { method: 'POST', body: JSON.stringify({ action_type: 'launch', params: { app_name: 'calc' } }) })}>Calculator</button>
                  <button className="btn-context-chip" onClick={() => req('/desktop/action', { method: 'POST', body: JSON.stringify({ action_type: 'launch', params: { app_name: 'code' } }) })}>VS Code</button>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* ======================= TAB 5: PRODUCTIVITY & DEV ======================= */}
        {subTab === 'productivity' && (
          <div style={{ marginTop: 20 }}>
            <div className="tools-cards-grid">
              <div className="tool-feature-card">
                <div className="feature-icon-badge" style={{ background: 'rgba(234, 179, 8, 0.1)', color: '#eab308' }}>
                  <GraduationCap size={20} />
                </div>
                <h4 className="feature-card-title">Kongu Coursework Deadline Extractor</h4>
                <p className="feature-card-desc">
                  Extract assignments, project paper deadlines, and exams from course syllabi and syllabus PDFs, registering alerts in your reminder calendar.
                </p>
                <button className="btn-primary" style={{ marginTop: 12 }} onClick={() => handleRunWorkflow('tpl_deadline_extractor')}>
                  <Play size={13} />
                  <span>Run Deadline Extractor</span>
                </button>
              </div>

              <div className="tool-feature-card">
                <div className="feature-icon-badge" style={{ background: 'rgba(168, 85, 247, 0.1)', color: '#c084fc' }}>
                  <Terminal size={20} />
                </div>
                <h4 className="feature-card-title">Developer CI & Git Commit Assistant</h4>
                <p className="feature-card-desc">
                  Analyzes unstaged changes in the repository, executes unit test suites (all 106 tests), and generates conventional Git commit messages with approval.
                </p>
                <button className="btn-primary" style={{ marginTop: 12 }} onClick={() => handleRunWorkflow('tpl_dev_assistant')}>
                  <Play size={13} />
                  <span>Run Test & Commit Assistant</span>
                </button>
              </div>

              <div className="tool-feature-card">
                <div className="feature-icon-badge" style={{ background: 'rgba(16, 185, 129, 0.1)', color: '#10b981' }}>
                  <TrendingUp size={20} />
                </div>
                <h4 className="feature-card-title">Monthly Expense & Finance Categorizer</h4>
                <p className="feature-card-desc">
                  Read-only local parser for statements and CSV expense exports. Calculates spending breakdowns and SIP investment calendars without transmitting data.
                </p>
                <button className="btn-primary" style={{ marginTop: 12 }} onClick={() => handleRunWorkflow('tpl_expense_analyzer')}>
                  <Play size={13} />
                  <span>Parse Statement</span>
                </button>
              </div>
            </div>
          </div>
        )}

        {/* ======================= TAB 6: EXECUTION HISTORY ======================= */}
        {subTab === 'history' && (
          <div style={{ marginTop: 20 }}>
            <div className="panel-box">
              <div className="panel-box-header">
                <div className="panel-box-title">
                  <Clock size={15} color="#38bdf8" />
                  <span>Live Automation Execution History ({executions.length})</span>
                </div>
              </div>
              <div style={{ padding: '16px 20px' }}>
                {executions.length === 0 ? (
                  <div style={{ textAlign: 'center', padding: 20, color: 'var(--text-muted)' }}>
                    No executions recorded yet. Run an automation to see real-time execution steps.
                  </div>
                ) : (
                  <div className="table-container">
                    <table className="cockpit-table">
                      <thead>
                        <tr>
                          <th>Execution ID</th>
                          <th>Workflow</th>
                          <th>Trigger</th>
                          <th>Status</th>
                          <th>Steps</th>
                          <th>Duration</th>
                          <th>Started At</th>
                        </tr>
                      </thead>
                      <tbody>
                        {executions.map((e) => (
                          <tr key={e.id}>
                            <td style={{ fontFamily: 'monospace', color: '#fff' }}>{e.id}</td>
                            <td style={{ color: '#c4b5fd', fontWeight: 500 }}>{e.workflow_name || e.workflow_id}</td>
                            <td style={{ fontSize: 11, color: 'var(--text-muted)' }}>{e.trigger_type}</td>
                            <td>
                              <span className={`status-badge ${e.status === 'completed' ? 'status-ok' : e.status === 'waiting_approval' ? 'status-warn' : 'status-danger'}`}>
                                {e.status.toUpperCase()}
                              </span>
                            </td>
                            <td style={{ fontSize: 11 }}>{e.completed_steps} / {e.total_steps || '-'}</td>
                            <td style={{ fontSize: 11, color: 'var(--text-muted)' }}>{e.duration_ms ? `${e.duration_ms} ms` : '-'}</td>
                            <td style={{ fontSize: 11, color: 'var(--text-muted)' }}>{e.started_at}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {/* ======================= TAB 7: INTEGRATIONS ======================= */}
        {subTab === 'integrations' && (
          <div style={{ marginTop: 20 }}>
            <div className="integrations-grid">
              {integrations.map((i) => (
                <div key={i.provider} className="integration-card">
                  <div className="integration-card-top">
                    <span className="integration-title">{i.display_name}</span>
                    <span className={`status-badge ${i.status === 'connected' || i.status === 'mock_mode' ? 'status-ok' : 'status-warn'}`}>
                      {i.status.toUpperCase()}
                    </span>
                  </div>
                  <p className="integration-desc">{i.description}</p>
                  <div className="integration-meta">
                    Auth: <code>{i.auth_type}</code> · Sync: {i.last_sync_at || 'Native'}
                  </div>
                  <div style={{ marginTop: 12 }}>
                    {i.status === 'disconnected' ? (
                      <button
                        className="btn-slot-test"
                        onClick={async () => {
                          await req(`/v1/integrations/${i.provider}/connect`, {
                            method: 'POST',
                            body: JSON.stringify({ mock_mode: true }),
                          });
                          loadAllData();
                        }}
                      >
                        Enable / Connect
                      </button>
                    ) : (
                      <button
                        className="btn-ghost-sm"
                        onClick={async () => {
                          await req(`/v1/integrations/${i.provider}/disconnect`, { method: 'POST' });
                          loadAllData();
                        }}
                      >
                        Disconnect
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* ======================= TAB 8: PRE-BUILT TEMPLATES ======================= */}
        {subTab === 'templates' && (
          <div style={{ marginTop: 20 }}>
            <div className="templates-grid">
              {templates.map((t) => (
                <div key={t.id} className="template-card">
                  <div className="template-top">
                    <span className="workflow-cat-badge">{t.category.toUpperCase()}</span>
                    <span style={{ fontSize: 11, color: '#eab308' }}>~{t.estimated_time_saved_min} min saved</span>
                  </div>
                  <h4 className="template-name">{t.name}</h4>
                  <p className="template-desc">{t.description}</p>
                  <div className="template-steps-preview">
                    Nodes: {t.nodes?.length || 0} Connected Steps
                  </div>
                  <button
                    className="btn-primary"
                    style={{ marginTop: 14, width: '100%' }}
                    onClick={() => handleInstantiateTemplate(t.id)}
                  >
                    <Plus size={14} />
                    <span>Instantiate Workflow</span>
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
