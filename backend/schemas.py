from pydantic import BaseModel
from typing import List, Optional, Any


# ─── HCP ──────────────────────────────────────────────────────────────────────

class HCPBase(BaseModel):
    name: str
    specialty: str
    hospital: str
    email: Optional[str] = None
    phone: Optional[str] = None

class HCPCreate(HCPBase):
    pass

class HCPOut(HCPBase):
    id: int
    last_interaction_date: Optional[str] = None

    class Config:
        from_attributes = True


# ─── MATERIAL ─────────────────────────────────────────────────────────────────

class MaterialBase(BaseModel):
    name: str
    type: str
    description: Optional[str] = None
    stock: int

class MaterialCreate(MaterialBase):
    pass

class MaterialOut(MaterialBase):
    id: int

    class Config:
        from_attributes = True


# ─── INTERACTION ──────────────────────────────────────────────────────────────

class InteractionBase(BaseModel):
    hcp_id: int
    type: str
    date: str
    time: Optional[str] = None
    topics: Optional[str] = None
    attendees: Optional[str] = None
    materials_shared: Optional[str] = None
    summary: Optional[str] = None
    next_action: Optional[str] = None
    status: Optional[str] = "Draft"

class InteractionCreate(InteractionBase):
    pass

class InteractionUpdate(BaseModel):
    type: Optional[str] = None
    date: Optional[str] = None
    time: Optional[str] = None
    topics: Optional[str] = None
    attendees: Optional[str] = None
    materials_shared: Optional[str] = None
    summary: Optional[str] = None
    next_action: Optional[str] = None
    status: Optional[str] = None

class InteractionOut(InteractionBase):
    id: int
    hcp: Optional[HCPOut] = None

    class Config:
        from_attributes = True


# ─── FOLLOW UP ────────────────────────────────────────────────────────────────

class FollowUpBase(BaseModel):
    interaction_id: int
    hcp_id: int
    task_description: str
    due_date: str
    status: Optional[str] = "Pending"

class FollowUpCreate(FollowUpBase):
    pass

class FollowUpOut(FollowUpBase):
    id: int

    class Config:
        from_attributes = True


# ─── CHAT ─────────────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = "default"
    current_form_state: Optional[dict] = None
    groq_api_key: Optional[str] = None

class ChatResponse(BaseModel):
    response: str
    form_updates: Optional[dict] = None
    action_triggered: Optional[str] = None
    args: Optional[dict] = None
