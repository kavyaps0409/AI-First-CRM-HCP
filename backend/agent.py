import os
import re
import json
from typing import TypedDict, List, Dict, Any, Optional
from datetime import datetime, timedelta
from dotenv import load_dotenv

from langgraph.graph import StateGraph, END
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage

import agent_tools

load_dotenv()

GROQ_API_KEY_ENV = os.getenv("GROQ_API_KEY", "")


# ─── LangGraph State ──────────────────────────────────────────────────────────

class AgentState(TypedDict):
    input_message: str
    messages: List[BaseMessage]
    current_form_state: Dict[str, Any]
    form_updates: Dict[str, Any]
    tool_calls: List[Dict[str, Any]]
    tool_outputs: List[Dict[str, Any]]
    ai_response: str
    action_triggered: Optional[str]
    action_args: Optional[Dict[str, Any]]
    groq_api_key: Optional[str]


# ─── Tool Executor ────────────────────────────────────────────────────────────

def execute_tool(tool_name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    print(f"[LangGraph] Running tool: '{tool_name}' | args: {args}")
    try:
        if tool_name == "search_hcp":
            return {"result": agent_tools.search_hcp(args.get("query", ""))}
        elif tool_name == "list_materials":
            return {"result": agent_tools.list_materials()}
        elif tool_name == "log_interaction":
            return {"result": agent_tools.log_interaction(
                hcp_id=int(args.get("hcp_id", 0)),
                type=args.get("type", "In-Person Meeting"),
                date=args.get("date", datetime.now().strftime("%Y-%m-%d")),
                time=args.get("time", datetime.now().strftime("%H:%M")),
                topics=args.get("topics", ""),
                attendees=args.get("attendees", ""),
                next_action=args.get("next_action", ""),
                status=args.get("status", "Draft"),
                materials_shared=args.get("materials_shared", ""),
                summary=args.get("summary", "")
            )}
        elif tool_name == "edit_interaction":
            return {"result": agent_tools.edit_interaction(
                interaction_id=int(args.get("interaction_id", 0)),
                fields=args.get("fields", {})
            )}
        elif tool_name == "generate_nba_followup":
            return {"result": agent_tools.generate_nba_followup(
                interaction_id=int(args.get("interaction_id", 0))
            )}
        else:
            return {"error": f"Unknown tool: {tool_name}"}
    except Exception as e:
        return {"error": str(e)}


# ─── Node 1: Agent Brain (LLM or Rule-Based Fallback) ────────────────────────

def run_agent_brain(state: AgentState) -> Dict[str, Any]:
    msg = state["input_message"]
    form = state.get("current_form_state") or {}
    form_updates: Dict[str, Any] = {}
    tool_calls: List[Dict[str, Any]] = []
    ai_response = ""
    raw_content = None

    current_date_str = datetime.now().strftime("%Y-%m-%d")
    current_time_str = datetime.now().strftime("%H:%M")

    # Use dynamic key from request, then fall back to env
    api_key = state.get("groq_api_key") or GROQ_API_KEY_ENV

    # ── LLM Path ──────────────────────────────────────────────────────────────
    if api_key:
        try:
            from langchain_groq import ChatGroq
            llm = ChatGroq(
                temperature=0.1,
                groq_api_key=api_key,
                model_name="gemma2-9b-it"
            )

            prompt = f"""You are an expert Life Sciences CRM Assistant for sales field reps.
Today's date: {current_date_str}  |  Current time: {current_time_str}

You have access to these 5 tools:
1. search_hcp(query: str) — Search doctors by name, specialty, or hospital
2. list_materials() — List available clinical brochures, drug samples, and materials with stock
3. log_interaction(hcp_id, type, date, time, topics, attendees, next_action, materials_shared, summary) — Save a new interaction log
4. edit_interaction(interaction_id, fields) — Update an existing interaction log
5. generate_nba_followup(interaction_id) — Generate the Next Best Action follow-up task

Rules:
- ALWAYS call search_hcp first when the user mentions a doctor name, to get the real hcp_id
- For dates: "yesterday" = {(datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")}, "today" = {current_date_str}, "last monday" = compute it
- Interaction type must be one of: "In-Person Meeting", "Video Call", "Email Follow-up", "Phone Call"
- If user says "log" or "save" or "met with Dr.", call log_interaction after searching the HCP
- If user says "edit", "change", "update" + interaction number, call edit_interaction
- If user says "nba", "next best action", "follow-up task", call generate_nba_followup
- If user says "materials", "stock", "brochures", "samples", call list_materials

Current form state: {json.dumps(form)}
User message: "{msg}"

Respond ONLY with this JSON (no markdown, no extra text):
{{
  "response": "Natural language reply to the user",
  "tool_calls": [
    {{"name": "tool_name", "args": {{...}}}}
  ],
  "form_updates": {{
    "hcp_id": 0,
    "hcp_name": "",
    "type": "",
    "date": "",
    "time": "",
    "topics": "",
    "attendees": "",
    "materials_shared": "",
    "next_action": "",
    "summary": ""
  }}
}}"""

            llm_response = llm.invoke([HumanMessage(content=prompt)])
            raw_content = llm_response.content.strip()

            # Strip markdown code blocks
            if "```json" in raw_content:
                raw_content = raw_content.split("```json")[1].split("```")[0].strip()
            elif "```" in raw_content:
                raw_content = raw_content.split("```")[1].split("```")[0].strip()

            # Extract JSON object using regex
            json_match = re.search(r'\{.*\}', raw_content, re.DOTALL)
            if json_match:
                raw_content = json_match.group(0)

            parsed = json.loads(raw_content)
            ai_response = parsed.get("response", "Processed.")
            tool_calls = parsed.get("tool_calls", [])
            form_updates = {k: v for k, v in parsed.get("form_updates", {}).items() if v}

        except Exception as e:
            print(f"[LangGraph] LLM error: {e}. Falling back to rule-based.")
            raw_content = None

    # ── Rule-Based Fallback (no API key, or LLM failed) ───────────────────────
    if not api_key or raw_content is None:
        lower_msg = msg.lower()
        hcp_id = form.get("hcp_id")
        date_str = form.get("date") or current_date_str
        time_str = form.get("time") or current_time_str
        meeting_type = form.get("type") or "In-Person Meeting"
        topics_str = form.get("topics") or ""
        attendees_str = form.get("attendees") or ""
        next_action_str = form.get("next_action") or ""

        # Date parsing
        if "yesterday" in lower_msg:
            date_str = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
            form_updates["date"] = date_str
        elif "today" in lower_msg:
            form_updates["date"] = current_date_str
            date_str = current_date_str
        elif "monday" in lower_msg:
            today = datetime.now()
            monday = today - timedelta(days=today.weekday())
            form_updates["date"] = monday.strftime("%Y-%m-%d")
            date_str = form_updates["date"]

        # Time parsing
        time_match = re.search(r'\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b|\b\d{2}:\d{2}\b', lower_msg)
        if time_match:
            form_updates["time"] = time_match.group(0)
            time_str = time_match.group(0)

        # Meeting type
        if any(w in lower_msg for w in ["video", "zoom", "teams", "virtual"]):
            meeting_type = "Video Call"
            form_updates["type"] = meeting_type
        elif "email" in lower_msg:
            meeting_type = "Email Follow-up"
            form_updates["type"] = meeting_type
        elif any(w in lower_msg for w in ["phone", "called"]):
            meeting_type = "Phone Call"
            form_updates["type"] = meeting_type
        elif any(w in lower_msg for w in ["person", "met", "visited", "clinic"]):
            meeting_type = "In-Person Meeting"
            form_updates["type"] = meeting_type

        # Attendees
        attendee_match = re.search(r'joined by ([a-zA-Z\s,]+?)(?:\.|,|and |$)', lower_msg)
        if attendee_match:
            form_updates["attendees"] = attendee_match.group(1).strip()

        # Next action
        followup_match = re.search(r'follow.?up ([^.]+)', lower_msg)
        if followup_match:
            form_updates["next_action"] = "Follow up: " + followup_match.group(1).strip()
        elif "follow up" in lower_msg or "follow-up" in lower_msg:
            form_updates["next_action"] = "Schedule follow-up with HCP"

        # Topics from materials keywords
        mat_keywords = {
            "cardiostart brochure": "Cardiostart Brochure",
            "cardiostart sample": "Cardiostart Trial Samples",
            "cardiostart trial": "Cardiostart Trial Samples",
            "vaccine": "Pediatric Vax Brochure",
            "oncoguard": "Oncoguard Trial PDF",
            "diasentry": "DiaSentry Starter Kit"
        }
        for kw, label in mat_keywords.items():
            if kw in lower_msg:
                topics_str += (", " if topics_str else "") + label
                form_updates["topics"] = topics_str.strip(", ")
                form_updates["materials_shared"] = label

        # HCP search triggers
        if any(w in lower_msg for w in ["search", "find", "look up", "dr.", "doctor", "met"]):
            tool_calls.append({"name": "search_hcp", "args": {"query": msg}})
            ai_response += "Searching for HCP in database... "

        # Material query
        if any(w in lower_msg for w in ["material", "sample", "brochure", "stock", "inventory"]):
            tool_calls.append({"name": "list_materials", "args": {}})
            ai_response += "Retrieving materials inventory... "

        # Log interaction
        if any(w in lower_msg for w in ["log", "save", "create", "meeting with", "met dr", "met with"]):
            if hcp_id:
                tool_calls.append({
                    "name": "log_interaction",
                    "args": {
                        "hcp_id": hcp_id,
                        "type": meeting_type,
                        "date": date_str,
                        "time": time_str,
                        "topics": form_updates.get("topics", topics_str) or "General discussion",
                        "attendees": form_updates.get("attendees", attendees_str) or "",
                        "next_action": form_updates.get("next_action", next_action_str) or ""
                    }
                })
                ai_response += f"Logging interaction for HCP ID {hcp_id}... "
            else:
                ai_response += "I need to know which doctor first. Try: 'search Dr. [Name]' first. "

        # Edit interaction
        elif any(w in lower_msg for w in ["edit", "change", "update"]):
            id_match = re.search(r'(?:interaction\s*|log\s*|#\s*)(\d+)', lower_msg)
            int_id = int(id_match.group(1)) if id_match else form.get("id")
            if int_id:
                edit_fields = {k: v for k, v in form_updates.items() if k in ["time","date","type","topics","attendees","next_action","materials_shared"]}
                tool_calls.append({"name": "edit_interaction", "args": {"interaction_id": int_id, "fields": edit_fields}})
                ai_response += f"Editing interaction #{int_id}... "
            else:
                ai_response += "Please specify which interaction number to edit (e.g. 'edit interaction 3'). "

        # NBA follow-up
        if any(w in lower_msg for w in ["nba", "next best action", "follow-up task", "generate follow"]):
            id_match = re.search(r'(?:interaction\s*|log\s*|#\s*)(\d+)', lower_msg)
            int_id = int(id_match.group(1)) if id_match else form.get("id")
            if int_id:
                tool_calls.append({"name": "generate_nba_followup", "args": {"interaction_id": int_id}})
                ai_response += f"Generating NBA follow-up for interaction #{int_id}... "
            else:
                ai_response += "Please specify the interaction number for NBA (e.g. 'nba for interaction 2'). "

        if not ai_response:
            ai_response = "Hello! I'm your CRM AI assistant. Try: 'Search Dr. [Name]', 'Log meeting with Dr. X today', 'Show materials', or 'Generate NBA for interaction 1'."

    return {
        "form_updates": form_updates,
        "tool_calls": tool_calls,
        "ai_response": ai_response,
        "action_triggered": None,
        "action_args": None,
    }


# ─── Node 2: Tool Executor Node ───────────────────────────────────────────────

def run_tool_executor(state: AgentState) -> Dict[str, Any]:
    tool_calls = state.get("tool_calls") or []
    tool_outputs = []
    form_updates = state.get("form_updates") or {}
    ai_response = state.get("ai_response") or ""

    for tool in tool_calls:
        name = tool.get("name")
        args = tool.get("args") or {}
        res = execute_tool(name, args)
        tool_outputs.append({"name": name, "args": args, "response": res})

        result = res.get("result")
        if result:
            if name == "log_interaction":
                form_updates["id"] = result.get("interaction_id")
                form_updates["status"] = "Draft"
                form_updates["hcp_id"] = result.get("hcp_id")
                form_updates["hcp_name"] = result.get("hcp_name", "")
                form_updates["type"] = result.get("type", "")
                form_updates["date"] = result.get("date", "")
                form_updates["time"] = result.get("time", "")
                form_updates["topics"] = result.get("topics", "")
                form_updates["attendees"] = result.get("attendees", "")
                form_updates["next_action"] = result.get("next_action", "")
                form_updates["materials_shared"] = result.get("materials_shared", "")
                ai_response += f"\n✅ Interaction Log #{result.get('interaction_id')} created for {result.get('hcp_name', 'HCP')}."

            elif name == "search_hcp":
                if isinstance(result, list) and len(result) > 0:
                    first = result[0]
                    form_updates["hcp_id"] = first["id"]
                    form_updates["hcp_name"] = first["name"]
                    form_updates["hcp_specialty"] = first["specialty"]
                    form_updates["hcp_hospital"] = first["hospital"]
                    names = ", ".join(h["name"] for h in result)
                    ai_response += f"\n🔍 Found: {names}"
                else:
                    ai_response += "\n❌ No HCPs found matching your query. Try adding them first."

            elif name == "list_materials":
                if isinstance(result, list) and len(result) > 0:
                    lines = [f"• {m['name']} ({m['type']}) — {m['stock']} in stock" for m in result]
                    ai_response += "\n📦 Materials:\n" + "\n".join(lines)
                else:
                    ai_response += "\n📦 No materials in database yet."

            elif name == "edit_interaction":
                form_updates["id"] = result.get("interaction_id")
                ai_response += f"\n✏️ Interaction #{result.get('interaction_id')} updated successfully."

            elif name == "generate_nba_followup":
                form_updates["next_action"] = f"[NBA] {result.get('task_description')} (Due: {result.get('due_date')})"
                ai_response += f"\n🎯 NBA Task: '{result.get('task_description')}' due {result.get('due_date')}."

        elif res.get("error"):
            ai_response += f"\n⚠️ Tool error: {res['error']}"

    return {
        "tool_outputs": tool_outputs,
        "form_updates": form_updates,
        "ai_response": ai_response
    }


# ─── Routing ──────────────────────────────────────────────────────────────────

def should_execute_tools(state: AgentState):
    calls = state.get("tool_calls") or []
    return "execute_tools" if len(calls) > 0 else END


# ─── Build LangGraph Workflow ─────────────────────────────────────────────────

workflow = StateGraph(AgentState)
workflow.add_node("brain", run_agent_brain)
workflow.add_node("execute_tools", run_tool_executor)
workflow.set_entry_point("brain")
workflow.add_conditional_edges("brain", should_execute_tools, {
    "execute_tools": "execute_tools",
    END: END
})
workflow.add_edge("execute_tools", END)

agent_compiled_graph = workflow.compile()


# ─── External Entry Point ─────────────────────────────────────────────────────

def run_crm_agent(
    user_message: str,
    current_form: Dict[str, Any] = None,
    groq_api_key: Optional[str] = None
) -> Dict[str, Any]:
    initial_state: AgentState = {
        "input_message": user_message,
        "messages": [HumanMessage(content=user_message)],
        "current_form_state": current_form or {},
        "form_updates": {},
        "tool_calls": [],
        "tool_outputs": [],
        "ai_response": "",
        "action_triggered": None,
        "action_args": None,
        "groq_api_key": groq_api_key
    }
    final = agent_compiled_graph.invoke(initial_state)
    return {
        "response": final["ai_response"],
        "form_updates": final["form_updates"],
        "tool_calls_executed": [t["name"] for t in final.get("tool_outputs", [])]
    }
