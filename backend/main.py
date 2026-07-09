from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from contextlib import asynccontextmanager
from typing import List

import models, schemas
from database import get_db
from seed import initialize_database
from agent import run_crm_agent


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
    yield


app = FastAPI(
    title="AI-First CRM HCP API",
    description="Backend for Healthcare Professional interactions via LangGraph AI.",
    version="2.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── HCP ENDPOINTS ────────────────────────────────────────────────────────────

@app.get("/api/hcps", response_model=List[schemas.HCPOut])
def list_hcp(db: Session = Depends(get_db)):
    return db.query(models.HCP).all()

@app.post("/api/hcps", response_model=schemas.HCPOut)
def create_hcp(hcp: schemas.HCPCreate, db: Session = Depends(get_db)):
    db_hcp = models.HCP(**hcp.dict())
    db.add(db_hcp)
    db.commit()
    db.refresh(db_hcp)
    return db_hcp

# ─── MATERIAL ENDPOINTS ───────────────────────────────────────────────────────

@app.get("/api/materials", response_model=List[schemas.MaterialOut])
def list_materials_api(db: Session = Depends(get_db)):
    return db.query(models.Material).all()

@app.post("/api/materials", response_model=schemas.MaterialOut)
def create_material(material: schemas.MaterialCreate, db: Session = Depends(get_db)):
    db_mat = models.Material(**material.dict())
    db.add(db_mat)
    db.commit()
    db.refresh(db_mat)
    return db_mat

# ─── INTERACTION ENDPOINTS ────────────────────────────────────────────────────

@app.get("/api/interactions", response_model=List[schemas.InteractionOut])
def list_interactions(db: Session = Depends(get_db)):
    return db.query(models.Interaction).order_by(models.Interaction.id.desc()).all()

@app.post("/api/interactions", response_model=schemas.InteractionOut)
def create_interaction(interaction: schemas.InteractionCreate, db: Session = Depends(get_db)):
    hcp = db.query(models.HCP).filter(models.HCP.id == interaction.hcp_id).first()
    if not hcp:
        raise HTTPException(status_code=404, detail="HCP not found")
    hcp.last_interaction_date = interaction.date
    db_interaction = models.Interaction(**interaction.dict())
    db.add(db_interaction)
    db.commit()
    db.refresh(db_interaction)
    return db_interaction

@app.put("/api/interactions/{interaction_id}", response_model=schemas.InteractionOut)
def update_interaction(interaction_id: int, fields: schemas.InteractionUpdate, db: Session = Depends(get_db)):
    db_interaction = db.query(models.Interaction).filter(models.Interaction.id == interaction_id).first()
    if not db_interaction:
        raise HTTPException(status_code=404, detail="Interaction not found")
    for key, value in fields.dict(exclude_unset=True).items():
        if key == "date" and value:
            hcp = db.query(models.HCP).filter(models.HCP.id == db_interaction.hcp_id).first()
            if hcp:
                hcp.last_interaction_date = value
        setattr(db_interaction, key, value)
    db.commit()
    db.refresh(db_interaction)
    return db_interaction

# ─── FOLLOW-UP ENDPOINTS ──────────────────────────────────────────────────────

@app.get("/api/followups", response_model=List[schemas.FollowUpOut])
def list_followups(db: Session = Depends(get_db)):
    return db.query(models.FollowUp).order_by(models.FollowUp.id.desc()).all()

# ─── AI CHAT ENDPOINT ─────────────────────────────────────────────────────────

@app.post("/api/chat", response_model=schemas.ChatResponse)
def chat_with_assistant(payload: schemas.ChatRequest):
    """
    Routes user message through the LangGraph agent which runs the 5 tools:
    search_hcp, list_materials, log_interaction, edit_interaction, generate_nba_followup.
    Returns AI response + form_updates to sync the read-only form on the frontend.
    """
    if not payload.message.strip():
        raise HTTPException(status_code=400, detail="Empty message not allowed.")
    try:
        agent_outcome = run_crm_agent(
            user_message=payload.message,
            current_form=payload.current_form_state,
            groq_api_key=payload.groq_api_key
        )
        return schemas.ChatResponse(
            response=agent_outcome.get("response", "Done."),
            form_updates=agent_outcome.get("form_updates", {}),
            action_triggered=", ".join(agent_outcome.get("tool_calls_executed", [])) or "None",
            args=None
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Agent error: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
