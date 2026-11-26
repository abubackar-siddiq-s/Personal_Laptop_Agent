from __future__ import annotations
import json
import uuid
from typing import Any
from fastapi import APIRouter, HTTPException, Depends

from app.core.db import conn
from app.automation.engine import automation_engine
from app.automation.integrations import IntegrationsManager
from app.automation.models import (
    WorkflowCreateReq, WorkflowUpdateReq, ApprovalDecisionReq, IntegrationConnectReq
)

api_v1_router = APIRouter(prefix="/v1", tags=["Automation Center"])

# 1. Cockpit Overview Stats
@api_v1_router.get("/stats")
def get_automation_stats():
    return automation_engine.get_stats()

# 2. Workflows CRUD
@api_v1_router.get("/automations")
def list_automations(category: str | None = None):
    with conn() as c:
        query = "SELECT * FROM automation_workflows"
        params = []
        if category:
            query += " WHERE category = ?"
            params.append(category)
        query += " ORDER BY created_at DESC"
        rows = c.execute(query, params).fetchall()

        out = []
        for r in rows:
            d = dict(r)
            d["nodes"] = json.loads(d["nodes_json"])
            d["edges"] = json.loads(d["edges_json"])
            d["enabled"] = bool(d["enabled"])
            out.append(d)
        return out

@api_v1_router.post("/automations")
def create_automation(req: WorkflowCreateReq):
    wf_id = f"wf_{uuid.uuid4().hex[:8]}"
    with conn() as c:
        c.execute("""
        INSERT INTO automation_workflows (
            id, name, description, category, enabled, status, trigger_type, nodes_json, edges_json
        ) VALUES (?, ?, ?, ?, ?, 'active', ?, ?, ?)
        """, (
            wf_id,
            req.name,
            req.description,
            req.category,
            1 if req.enabled else 0,
            req.trigger_type,
            json.dumps([n.dict() for n in req.nodes]),
            json.dumps([e.dict() for e in req.edges]),
        ))

        # Register trigger in automation_triggers
        trigger_node = next((n for n in req.nodes if n.type == "trigger"), None)
        if trigger_node:
            trig_id = f"trig_{uuid.uuid4().hex[:8]}"
            c.execute("""
            INSERT INTO automation_triggers (id, workflow_id, trigger_type, config_json, enabled)
            VALUES (?, ?, ?, ?, ?)
            """, (trig_id, wf_id, req.trigger_type, json.dumps(trigger_node.config), 1 if req.enabled else 0))

    return {"success": True, "id": wf_id, "name": req.name}

@api_v1_router.get("/automations/{workflow_id}")
def get_automation(workflow_id: str):
    with conn() as c:
        row = c.execute("SELECT * FROM automation_workflows WHERE id = ?", (workflow_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Workflow not found")
        d = dict(row)
        d["nodes"] = json.loads(d["nodes_json"])
        d["edges"] = json.loads(d["edges_json"])
        d["enabled"] = bool(d["enabled"])
        return d

@api_v1_router.put("/automations/{workflow_id}")
def update_automation(workflow_id: str, req: WorkflowUpdateReq):
    with conn() as c:
        row = c.execute("SELECT * FROM automation_workflows WHERE id = ?", (workflow_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Workflow not found")

        updates = []
        params = []
        if req.name is not None:
            updates.append("name = ?")
            params.append(req.name)
        if req.description is not None:
            updates.append("description = ?")
            params.append(req.description)
        if req.category is not None:
            updates.append("category = ?")
            params.append(req.category)
        if req.trigger_type is not None:
            updates.append("trigger_type = ?")
            params.append(req.trigger_type)
        if req.enabled is not None:
            updates.append("enabled = ?")
            params.append(1 if req.enabled else 0)
        if req.status is not None:
            updates.append("status = ?")
            params.append(req.status)
        if req.nodes is not None:
            updates.append("nodes_json = ?")
            params.append(json.dumps([n.dict() for n in req.nodes]))
        if req.edges is not None:
            updates.append("edges_json = ?")
            params.append(json.dumps([e.dict() for e in req.edges]))

        if updates:
            updates.append("updated_at = CURRENT_TIMESTAMP")
            params.append(workflow_id)
            c.execute(f"UPDATE automation_workflows SET {', '.join(updates)} WHERE id = ?", params)

    return {"success": True, "id": workflow_id}

@api_v1_router.delete("/automations/{workflow_id}")
def delete_automation(workflow_id: str):
    with conn() as c:
        c.execute("DELETE FROM automation_workflows WHERE id = ?", (workflow_id,))
    return {"success": True, "deleted": workflow_id}

@api_v1_router.post("/automations/{workflow_id}/run")
async def run_automation(workflow_id: str):
    try:
        exec_id = await automation_engine.execute_workflow(workflow_id, trigger_type="manual")
        return {"success": True, "execution_id": exec_id}
    except Exception as e:
        raise HTTPException(400, str(e))

@api_v1_router.post("/automations/{workflow_id}/duplicate")
def duplicate_automation(workflow_id: str):
    with conn() as c:
        row = c.execute("SELECT * FROM automation_workflows WHERE id = ?", (workflow_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Workflow not found")
        new_id = f"wf_{uuid.uuid4().hex[:8]}"
        c.execute("""
        INSERT INTO automation_workflows (
            id, name, description, category, enabled, status, trigger_type, nodes_json, edges_json
        ) VALUES (?, ?, ?, ?, 1, 'active', ?, ?, ?)
        """, (
            new_id,
            f"{row['name']} (Copy)",
            row['description'],
            row['category'],
            row['trigger_type'],
            row['nodes_json'],
            row['edges_json'],
        ))
    return {"success": True, "id": new_id, "name": f"{row['name']} (Copy)"}

# 3. Executions & Steps
@api_v1_router.get("/executions")
def list_executions(limit: int = 25):
    with conn() as c:
        rows = c.execute("""
        SELECT e.*, w.name as workflow_name 
        FROM automation_executions e
        LEFT JOIN automation_workflows w ON e.workflow_id = w.id
        ORDER BY e.started_at DESC LIMIT ?
        """, (limit,)).fetchall()
        return [dict(r) for r in rows]

@api_v1_router.get("/executions/{execution_id}")
def get_execution(execution_id: str):
    with conn() as c:
        exec_row = c.execute("""
        SELECT e.*, w.name as workflow_name 
        FROM automation_executions e
        LEFT JOIN automation_workflows w ON e.workflow_id = w.id
        WHERE e.id = ?
        """, (execution_id,)).fetchone()
        if not exec_row:
            raise HTTPException(404, "Execution not found")

        steps = c.execute("""
        SELECT * FROM automation_execution_steps WHERE execution_id = ? ORDER BY started_at ASC
        """, (execution_id,)).fetchall()

        d = dict(exec_row)
        d["steps"] = [dict(s) for s in steps]
        return d

@api_v1_router.post("/executions/{execution_id}/cancel")
async def cancel_execution(execution_id: str):
    success = await automation_engine.cancel_execution(execution_id)
    return {"success": success}

# 4. Approvals Gate
@api_v1_router.get("/approvals")
def list_approvals():
    with conn() as c:
        rows = c.execute("""
        SELECT a.*, w.name as workflow_name 
        FROM automation_approvals a
        LEFT JOIN automation_workflows w ON a.workflow_id = w.id
        WHERE a.status = 'pending'
        ORDER BY a.created_at DESC
        """).fetchall()
        return [dict(r) for r in rows]

@api_v1_router.post("/approvals/{approval_id}")
async def decide_approval(approval_id: str, req: ApprovalDecisionReq):
    try:
        res = await automation_engine.approve_and_resume(approval_id, req.decision, req.decision_by)
        return res
    except Exception as e:
        raise HTTPException(400, str(e))

# 5. Integrations & Gmail
@api_v1_router.get("/integrations")
def list_integrations():
    return IntegrationsManager.get_all_integrations()

@api_v1_router.post("/integrations/{provider}/connect")
def connect_integration(provider: str, req: IntegrationConnectReq):
    return IntegrationsManager.connect_integration(provider, req.credentials, req.mock_mode)

@api_v1_router.post("/integrations/{provider}/disconnect")
def disconnect_integration(provider: str):
    return IntegrationsManager.disconnect_integration(provider)

@api_v1_router.get("/integrations/gmail/emails")
def get_gmail_emails(limit: int = 5):
    return IntegrationsManager.fetch_mock_or_real_emails(limit=limit)

# 6. Templates
@api_v1_router.get("/templates")
def list_templates():
    with conn() as c:
        rows = c.execute("SELECT * FROM automation_templates ORDER BY name ASC").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["nodes"] = json.loads(d["nodes_json"])
            d["edges"] = json.loads(d["edges_json"])
            out.append(d)
        return out

@api_v1_router.post("/templates/{template_id}/instantiate")
def instantiate_template(template_id: str):
    with conn() as c:
        tpl = c.execute("SELECT * FROM automation_templates WHERE id = ?", (template_id,)).fetchone()
        if not tpl:
            raise HTTPException(404, "Template not found")

        new_wf_id = f"wf_{uuid.uuid4().hex[:8]}"
        c.execute("""
        INSERT INTO automation_workflows (
            id, name, description, category, enabled, status, trigger_type, nodes_json, edges_json
        ) VALUES (?, ?, ?, ?, 1, 'active', 'manual', ?, ?)
        """, (
            new_wf_id,
            tpl["name"],
            tpl["description"],
            tpl["category"],
            tpl["nodes_json"],
            tpl["edges_json"],
        ))

    return {"success": True, "id": new_wf_id, "name": tpl["name"]}
