# AI-First CRM HCP Module – Log Interaction Screen

This is a premium, AI-first Customer Relationship Management (CRM) system healthcare professional (HCP) module built for life sciences sales representatives. It allows logging medical discussions with physicians via either a structured form or an interactive conversational chat interface.

The system uses **LangGraph** to coordinate multi-tool AI actions, supporting structured entity extraction, automatic meeting log drafting, and Next Best Action (NBA) follow-up task generation.

---

## 🚀 Tech Stack

- **Frontend**: React UI with Redux Toolkit for state management, custom CSS styling, and Google Font (Inter).
- **Backend**: Python with FastAPI.
- **AI Agent Framework**: LangGraph.
- **LLM**: Groq API Client with `gemma2-9b-it` model integration.
- **Database**: SQLite (Robust local file database, automatically seeds on startup).

---

## 🛠️ Installation & Setup

Make sure you have **Python 3.10+** and **Node.js 18+** installed.

### 1. Run the Backend Server
1. Navigate to the backend directory:
   ```bash
   cd backend
   ```
2. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the FastAPI application:
   ```bash
   python main.py
   ```
   *Note: This automatically initializes and seeds the SQLite database (`crm_hcp.db`) with sample doctors and clinical brochures.*
   *The Swagger API documentation will be available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).*

### 2. Run the Frontend Development Server
1. In a new terminal tab, navigate to the frontend directory:
   ```bash
   cd frontend
   ```
2. Run the development server:
   ```bash
   npm run dev
   ```
3. Open your browser and go to the local URL (typically [http://localhost:5173/](http://localhost:5173/)).

---

## ⚙️ Groq API Key Setup

To evaluate LLM-based entity extraction and summarization:
1. Click the **Gear (Settings)** icon in the top right corner of the web application.
2. Paste your **Groq API Key** (typically starting with `gsk_...`).
3. Click **Save Changes**.
4. The frontend will automatically append your key to all chat requests sent to the backend.

*Note: If no API key is configured, the backend automatically falls back to a robust, rule-based NLP matcher to ensure all tools and UI form updates trigger successfully.*

---

## 🧪 Demo Script: The 5 LangGraph Tools

Here is how to test all five LangGraph tools during your video walkthrough:

### 1. Search HCP (`search_hcp`)
- **Action**: Type `search Doctor Jane` or `find Dr Smith` in the chat.
- **Effect**: The AI searches the database, lists the matching doctors, and links the matched HCP details (ID, hospital, specialty) into the structured form on the left.

### 2. List Inventory Materials (`list_materials`)
- **Action**: Type `what clinical materials do we have?` or `show brochures`.
- **Effect**: The AI pulls the active sample stock levels (e.g. Cardiostart Brochure, DiaSentry Kit) and displays them in the chat.

### 3. Log Interaction (`log_interaction`)
- **Action**: Type:
  > *`Met with Dr. Jane Smith yesterday, discussed Cardiostart brochure, joined by John, follow up next week`*
- **Effect**: The AI calculates the correct relative date (e.g., yesterday's YYYY-MM-DD), extracts topics/attendees, creates a draft log in the database, sets the ID, and **flashes the form fields green** to show they were automatically pre-filled.

### 4. Edit Interaction (`edit_interaction`)
- **Action**: Load a log (e.g. click any row in the "Interaction Log Logs" table at the bottom). Then type in chat:
  > *`edit this interaction: update next-action to schedule follow-up call`*
- **Effect**: The AI calls the edit tool, saves the updated fields to the database, and updates the form.

### 5. Next Best Action (`generate_nba_followup`)
- **Action**: Type `generate nba task for interaction 1` or `nba follow-up`.
- **Effect**: The AI analyzes the discussion topics and automatically creates a pending follow-up task (with a computed due date) in the sidebar.
