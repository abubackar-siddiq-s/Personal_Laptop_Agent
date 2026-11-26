from __future__ import annotations
from typing import Any, Literal
from pydantic import BaseModel, Field

class WorkflowNode(BaseModel):
    id: str
    type: str  # trigger, condition, ai, action
    category: str | None = None
    label: str
    config: dict[str, Any] = Field(default_factory=dict)
    position: dict[str, float] = Field(default_factory=lambda: {"x": 100, "y": 100})

class WorkflowEdge(BaseModel):
    id: str
    source: str
    target: str
    sourceHandle: str | None = None
    targetHandle: str | None = None
    label: str | None = None

class WorkflowCreateReq(BaseModel):
    name: str = Field(..., description="Unique workflow name")
    description: str | None = Field(None, description="Detailed description")
    category: str = Field("general", description="Category: email, file, browser, dev, student, finance, general")
    trigger_type: str = Field("manual", description="Trigger: manual, schedule, file_event, email_event, webhook")
    nodes: list[WorkflowNode] = Field(default_factory=list)
    edges: list[WorkflowEdge] = Field(default_factory=list)
    enabled: bool = True

class WorkflowUpdateReq(BaseModel):
    name: str | None = None
    description: str | None = None
    category: str | None = None
    trigger_type: str | None = None
    nodes: list[WorkflowNode] | None = None
    edges: list[WorkflowEdge] | None = None
    enabled: bool | None = None
    status: str | None = None

class TriggerConfigReq(BaseModel):
    trigger_type: str
    config: dict[str, Any]
    enabled: bool = True

class ApprovalDecisionReq(BaseModel):
    decision: Literal["approved", "denied"]
    decision_by: str = "user"
    reason: str | None = None

class IntegrationConnectReq(BaseModel):
    auth_type: str = "oauth2"
    credentials: dict[str, Any] = Field(default_factory=dict)
    mock_mode: bool = False
