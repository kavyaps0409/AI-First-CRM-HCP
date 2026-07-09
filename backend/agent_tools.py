from database import SessionLocal
from models import HCP, Material, Interaction, FollowUp
from datetime import datetime, timedelta
import json


def get_db_session():
    return SessionLocal()


# ─── TOOL 1: Search HCP ───────────────────────────────────────────────────────

def search_hcp(query: str):
    """
    Search the database for HCPs matching name, specialty, or hospital.
    Returns a list of matching doctors from the live database.
    """
    db = get_db_session()
    try:
        results = db.query(HCP).filter(
            (HCP.name.ilike(f"%{query}%")) |
            (HCP.specialty.ilike(f"%{query}%")) |
            (HCP.hospital.ilike(f"%{query}%"))
        ).all()
        return [
            {
                "id": hcp.id,
                "name": hcp.name,
                "specialty": hcp.specialty,
                "hospital": hcp.hospital,
                "email": hcp.email,
                "phone": hcp.phone,
                "last_interaction_date": hcp.last_interaction_date
            }
            for hcp in results
        ]
    finally:
        db.close()


# ─── TOOL 2: List Materials ───────────────────────────────────────────────────

def list_materials():
    """
    Retrieve all clinical study papers, brochures, and drug samples from live DB.
    """
    db = get_db_session()
    try:
        materials = db.query(Material).all()
        return [
            {
                "id": mat.id,
                "name": mat.name,
                "type": mat.type,
                "description": mat.description,
                "stock": mat.stock
            }
            for mat in materials
        ]
    finally:
        db.close()


# ─── TOOL 3: Log Interaction ──────────────────────────────────────────────────

def log_interaction(
    hcp_id: int, type: str, date: str, time: str = None,
    topics: str = None, attendees: str = None,
    next_action: str = None, status: str = "Draft",
    materials_shared: str = None, summary: str = None
):
    """
    Create a new real interaction log entry in the database.
    The LLM extracts all fields from the user's natural language message.
    Updates the HCP's last_interaction_date automatically.
    """
    db = get_db_session()
    try:
        hcp = db.query(HCP).filter(HCP.id == hcp_id).first()
        if not hcp:
            return {"error": f"HCP with ID {hcp_id} not found in database."}

        # Update the HCP's last interaction date
        hcp.last_interaction_date = date

        new_int = Interaction(
            hcp_id=hcp_id,
            type=type or "In-Person Meeting",
            date=date or datetime.now().strftime("%Y-%m-%d"),
            time=time or datetime.now().strftime("%H:%M"),
            topics=topics or "",
            attendees=attendees or "",
            materials_shared=materials_shared or "",
            summary=summary or "",
            next_action=next_action or "",
            status=status
        )
        db.add(new_int)
        db.commit()
        db.refresh(new_int)

        return {
            "success": True,
            "interaction_id": new_int.id,
            "hcp_id": new_int.hcp_id,
            "hcp_name": hcp.name,
            "type": new_int.type,
            "date": new_int.date,
            "time": new_int.time,
            "topics": new_int.topics,
            "attendees": new_int.attendees,
            "materials_shared": new_int.materials_shared,
            "next_action": new_int.next_action,
            "status": new_int.status
        }
    except Exception as e:
        db.rollback()
        return {"error": str(e)}
    finally:
        db.close()


# ─── TOOL 4: Edit Interaction ─────────────────────────────────────────────────

def edit_interaction(interaction_id: int, fields: dict):
    """
    Edit specific fields of an existing interaction log.
    Supports: date, type, topics, attendees, next_action, status, materials_shared, summary, time.
    """
    db = get_db_session()
    try:
        interaction = db.query(Interaction).filter(Interaction.id == interaction_id).first()
        if not interaction:
            return {"error": f"Interaction #{interaction_id} not found."}

        for key, value in fields.items():
            if hasattr(interaction, key) and value is not None:
                if key == "date":
                    hcp = db.query(HCP).filter(HCP.id == interaction.hcp_id).first()
                    if hcp:
                        hcp.last_interaction_date = value
                setattr(interaction, key, value)

        db.commit()
        db.refresh(interaction)

        return {
            "success": True,
            "interaction_id": interaction.id,
            "hcp_id": interaction.hcp_id,
            "type": interaction.type,
            "date": interaction.date,
            "time": interaction.time,
            "topics": interaction.topics,
            "attendees": interaction.attendees,
            "next_action": interaction.next_action,
            "status": interaction.status,
            "materials_shared": interaction.materials_shared
        }
    except Exception as e:
        db.rollback()
        return {"error": str(e)}
    finally:
        db.close()


# ─── TOOL 5: Generate NBA Follow-Up ──────────────────────────────────────────

def generate_nba_followup(interaction_id: int):
    """
    Analyzes discussion topics from an interaction and generates a smart
    Next Best Action (NBA) follow-up task saved to the follow_ups table.
    """
    db = get_db_session()
    try:
        interaction = db.query(Interaction).filter(Interaction.id == interaction_id).first()
        if not interaction:
            return {"error": f"Interaction #{interaction_id} not found."}

        hcp = db.query(HCP).filter(HCP.id == interaction.hcp_id).first()
        doctor_name = hcp.name if hcp else "the Doctor"

        topics = (interaction.topics or "").lower()
        next_action_text = (interaction.next_action or "").lower()

        # Smart follow-up logic based on discussed content
        task_desc = f"Send follow-up summary to {doctor_name}."
        days_ahead = 7

        if "sample" in topics or "sample" in next_action_text:
            task_desc = f"Call {doctor_name} to check feedback on provided drug samples."
            days_ahead = 5
        elif "brochure" in topics or "brochure" in next_action_text:
            task_desc = f"Email digital clinical brochure to {doctor_name}."
            days_ahead = 3
        elif "trial" in topics or "oncology" in topics or "study" in topics:
            task_desc = f"Share clinical trial peer-reviewed report with {doctor_name}."
            days_ahead = 4
        elif any(w in next_action_text for w in ["schedule", "appointment", "follow"]):
            task_desc = f"Schedule a follow-up visit with {doctor_name}."
            days_ahead = 14
        elif "device" in topics or "kit" in topics or "monitor" in topics:
            task_desc = f"Check device feedback and provide support to {doctor_name}."
            days_ahead = 5

        due_date = (datetime.now() + timedelta(days=days_ahead)).strftime("%Y-%m-%d")

        new_followup = FollowUp(
            interaction_id=interaction_id,
            hcp_id=interaction.hcp_id,
            task_description=task_desc,
            due_date=due_date,
            status="Pending"
        )
        db.add(new_followup)

        # Update interaction's next_action to reflect the NBA task
        interaction.next_action = f"[NBA] {task_desc} (Due: {due_date})"

        db.commit()
        db.refresh(new_followup)

        return {
            "success": True,
            "follow_up_id": new_followup.id,
            "interaction_id": new_followup.interaction_id,
            "hcp_id": new_followup.hcp_id,
            "task_description": new_followup.task_description,
            "due_date": new_followup.due_date,
            "status": new_followup.status,
            "nba_message": f"NBA task created: '{task_desc}' due {due_date}."
        }
    except Exception as e:
        db.rollback()
        return {"error": str(e)}
    finally:
        db.close()
