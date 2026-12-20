"""Tasks, orchestrator command, and approval API routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.core.orchestrator import orchestrator

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


class CommandRequest(BaseModel):
    text: str
    prefer_cloud: bool = False
    dry_run: bool = False


class ApprovalDecision(BaseModel):
    approved: bool


class ExecuteFormRequest(BaseModel):
    submit: bool = False
    headless: bool = True


@router.post("/command")
async def run_command(body: CommandRequest) -> dict:
    return await orchestrator.handle_command(body.text, prefer_cloud=body.prefer_cloud, dry_run=body.dry_run)


@router.get("/approvals")
def list_approvals() -> dict:
    return {"pending": orchestrator.approvals.list_pending()}


@router.post("/approvals/{approval_id}")
def resolve_approval(approval_id: str, body: ApprovalDecision) -> dict:
    resolved = orchestrator.approvals.resolve(approval_id, approved=body.approved)
    if not resolved:
        raise HTTPException(status_code=404, detail="Approval request not found.")
    orchestrator.permissions.log_event("approval_resolved", resolved["status"], {"id": approval_id})
    return resolved


@router.post("/approvals/{approval_id}/execute")
async def execute_approved_form(approval_id: str, body: ExecuteFormRequest) -> dict:
    res = await orchestrator.browser.execute_approved_submission(
        approval_id,
        submit=body.submit,
        headless=body.headless,
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Execution blocked or failed."))
    return res
