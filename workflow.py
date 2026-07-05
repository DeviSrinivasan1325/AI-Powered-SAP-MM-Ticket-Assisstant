"""
Multi-Agent SAP MM Ticket Resolution System using LangGraph.

Agents:
  1. TicketClassificationAgent  – categorises the ticket
  2. KnowledgeRetrievalAgent    – RAG search over KB + historical tickets
  3. ResolutionAgent            – generates step-by-step resolution
  4. FeedbackAgent              – interprets user feedback
  5. EscalationAgent            – builds escalation report for consultant
  6. TicketSummarizationAgent   – produces human-readable ticket summary
"""

from __future__ import annotations

import json
import os
from typing import TypedDict, Literal

from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import StateGraph, END


# ──────────────────────────────────────────────────────────────────────────────
# Shared LLM factory
# ──────────────────────────────────────────────────────────────────────────────
def get_llm(temperature: float = 0.3) -> ChatGroq:
    api_key = os.getenv("GROQ_API_KEY", "")
    if not api_key:
        raise ValueError("GROQ_API_KEY not set. Please enter your API key in the sidebar.")
    return ChatGroq(
        model="llama-3.3-70b-versatile",
        temperature=temperature,
        groq_api_key=api_key,
        max_tokens=1024,
    )


# ──────────────────────────────────────────────────────────────────────────────
# Graph State
# ──────────────────────────────────────────────────────────────────────────────
class TicketState(TypedDict):
    # Core
    ticket_id: int
    ticket_number: str
    issue_text: str
    user_name: str

    # Classification
    category: str
    subcategory: str
    priority: str
    classification_reasoning: str

    # Retrieval
    retrieved_docs: list[dict]
    similar_ticket_count: int

    # Resolution
    ai_response: str
    ai_confidence: float

    # Feedback
    user_feedback: str
    feedback_received: bool

    # Escalation
    escalated: bool
    escalation_summary: str

    # Summary
    ticket_summary: str

    # Flow control
    next_step: str
    error: str


# ──────────────────────────────────────────────────────────────────────────────
# Agent 1 – Ticket Classification
# ──────────────────────────────────────────────────────────────────────────────
def classification_agent(state: TicketState) -> TicketState:
    """Classify ticket into category, subcategory, and priority."""
    try:
        llm = get_llm(temperature=0.1)
    except ValueError as e:
        state["category"] = "Other"
        state["subcategory"] = "General"
        state["priority"] = "Medium"
        state["classification_reasoning"] = "No API key configured."
        state["error"] = str(e)
        return state

    system_prompt = """You are an SAP MM support ticket classification expert.
Analyse the given support ticket and return a JSON object with exactly these keys:
- category: one of [Purchase Order, Purchase Requisition, Vendor Master,
  Invoice Verification, Inventory Management, Material Master,
  Goods Receipt, Service Procurement, Subcontracting, Consignment, Other]
- subcategory: a specific sub-issue within the category (e.g. "Release Strategy",
  "Authorization", "Account Assignment", "Posting Period", "Price Variance")
- priority: one of [Low, Medium, High, Critical]
  (Critical = system down / blocking business; High = major business impact;
   Medium = workaround exists; Low = cosmetic/informational)
- reasoning: one concise sentence explaining your classification

Return ONLY valid JSON. No markdown, no extra text."""

    try:
        response = llm.invoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=f"Support ticket:\n{state['issue_text']}"),
        ])
        raw = response.content.strip().replace("```json", "").replace("```", "").strip()
        data = json.loads(raw)
        state["category"] = data.get("category", "Other")
        state["subcategory"] = data.get("subcategory", "General")
        state["priority"] = data.get("priority", "Medium")
        state["classification_reasoning"] = data.get("reasoning", "")
    except Exception as e:
        state["category"] = "Other"
        state["subcategory"] = "General"
        state["priority"] = "Medium"
        state["classification_reasoning"] = ""
        state["error"] = f"Classification error: {e}"

    return state


# ──────────────────────────────────────────────────────────────────────────────
# Agent 2 – Knowledge Retrieval (RAG)
# ──────────────────────────────────────────────────────────────────────────────
def knowledge_retrieval_agent(state: TicketState) -> TicketState:
    """Retrieve similar tickets and KB articles using FAISS similarity search."""
    try:
        from utils.vector_store import load_vector_store

        vs = load_vector_store()
        if vs is None:
            state["retrieved_docs"] = []
            state["similar_ticket_count"] = 0
            return state

        query = f"{state['category']} {state['subcategory']} {state['issue_text']}"
        results = vs.similarity_search_with_score(query, k=6)

        docs = []
        ticket_count = 0
        for doc, score in results:
            meta = doc.metadata
            # FAISS L2 distance → rough similarity (lower distance = more similar)
            similarity = max(0.0, round(1.0 - (score / 4.0), 4))
            entry = {
                "text": doc.page_content,
                "source": meta.get("source", "unknown"),
                "similarity": similarity,
                "category": meta.get("category", ""),
            }
            if meta.get("source") == "historical_tickets":
                entry["ticket_id"] = meta.get("ticket_id", "")
                entry["resolution"] = meta.get("resolution", "")
                entry["description"] = meta.get("description", "")
                ticket_count += 1
            elif meta.get("source") == "knowledge_base":
                entry["article_id"] = meta.get("article_id", "")
                entry["title"] = meta.get("title", "")
            docs.append(entry)

        state["retrieved_docs"] = docs
        state["similar_ticket_count"] = ticket_count
    except Exception as e:
        state["retrieved_docs"] = []
        state["similar_ticket_count"] = 0
        state["error"] = f"Retrieval error: {e}"

    return state


# ──────────────────────────────────────────────────────────────────────────────
# Agent 3 – Resolution
# ──────────────────────────────────────────────────────────────────────────────
def resolution_agent(state: TicketState) -> TicketState:
    """Generate a step-by-step resolution based on retrieved knowledge."""
    try:
        llm = get_llm(temperature=0.4)
    except ValueError as e:
        state["ai_response"] = f"❌ {e}"
        state["ai_confidence"] = 0.0
        return state

    # Build context from retrieved docs
    context_parts = []
    for doc in state.get("retrieved_docs", []):
        if doc["source"] == "historical_tickets":
            context_parts.append(
                f"[Similar Ticket {doc.get('ticket_id','?')}]\n"
                f"Issue: {doc.get('description', '')}\n"
                f"Resolution: {doc.get('resolution', '')}"
            )
        else:
            content = doc["text"].split("Content:")[-1].strip()[:600]
            context_parts.append(f"[KB: {doc.get('title','Article')}]\n{content}")

    context = "\n\n---\n\n".join(context_parts) if context_parts else "No similar cases found in knowledge base."

    system_prompt = """You are a senior SAP MM support consultant with 10+ years of experience.
Using the provided context from historical tickets and the knowledge base, 
generate a clear, actionable resolution for the user's issue.

Your response MUST follow this exact structure:
**Root Cause:**
[1-2 sentences explaining why this issue occurs]

**Step-by-Step Resolution:**
1. [Action with transaction code if applicable]
2. [Action]
3. [Action]
... (as many steps as needed)

**Key Transaction Codes:**
[List relevant SAP TX codes, e.g. ME21N, SPRO, MM02]

**Preventive Measures:**
[1-2 tips to avoid this issue in future]

End your response with exactly this line:
CONFIDENCE: <decimal between 0.0 and 1.0>

Base confidence on how closely the retrieved context matches the issue.
If context is very relevant: 0.75-0.95. Partial match: 0.50-0.74. Low match: 0.20-0.49."""

    user_prompt = f"""User Issue: {state['issue_text']}

Category: {state['category']} / {state['subcategory']}
Priority: {state['priority']}

Retrieved Knowledge Base Context:
{context}

Provide resolution:"""

    try:
        response = llm.invoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ])
        full_response = response.content.strip()

        # Extract confidence score
        confidence = 0.6
        lines = full_response.split("\n")
        clean_lines = []
        for line in lines:
            if line.strip().upper().startswith("CONFIDENCE:"):
                try:
                    confidence = float(line.split(":")[-1].strip())
                    confidence = max(0.0, min(1.0, confidence))
                except ValueError:
                    pass
            else:
                clean_lines.append(line)

        state["ai_response"] = "\n".join(clean_lines).strip()
        state["ai_confidence"] = confidence
    except Exception as e:
        state["ai_response"] = (
            "❌ Unable to generate resolution. Please ensure your Groq API key is configured correctly.\n\n"
            f"Error details: {e}"
        )
        state["ai_confidence"] = 0.0
        state["error"] = f"Resolution error: {e}"

    return state


# ──────────────────────────────────────────────────────────────────────────────
# Agent 4 – Feedback Interpreter
# ──────────────────────────────────────────────────────────────────────────────
def feedback_agent(state: TicketState) -> TicketState:
    """Interpret user feedback sentiment and set next flow step."""
    feedback = state.get("user_feedback", "").strip().lower()

    positive_kw = {"yes", "resolved", "fixed", "worked", "solved", "thanks", "thank you",
                   "ok", "okay", "great", "perfect", "done", "success", "helpful", "working"}
    negative_kw = {"no", "not", "didn't", "doesnt", "doesn't", "still", "issue",
                   "problem", "fail", "failed", "wrong", "unresolved", "same", "error",
                   "again", "broken", "stuck", "help", "cannot", "can't"}

    is_positive = any(kw in feedback for kw in positive_kw)
    is_negative = any(kw in feedback for kw in negative_kw)

    if is_positive and not is_negative:
        state["next_step"] = "close"
    else:
        state["next_step"] = "escalate"

    state["feedback_received"] = True
    return state


# ──────────────────────────────────────────────────────────────────────────────
# Agent 5 – Escalation
# ──────────────────────────────────────────────────────────────────────────────
def escalation_agent(state: TicketState) -> TicketState:
    """Build a structured escalation report for the SAP MM consultant."""
    try:
        llm = get_llm(temperature=0.2)
        system_prompt = """You are an SAP MM escalation coordinator.
Create a structured, professional escalation report for an SAP MM support consultant.
The report must be actionable and allow the consultant to start working immediately."""

        user_prompt = f"""Create an escalation report for this unresolved SAP MM ticket:

TICKET DETAILS
==============
Ticket Number : {state['ticket_number']}
Reported By   : {state['user_name']}
Category      : {state['category']} / {state['subcategory']}
Priority      : {state['priority']}
AI Confidence : {state['ai_confidence']:.0%}
Similar Cases : {state['similar_ticket_count']} found in knowledge base

ORIGINAL ISSUE
==============
{state['issue_text']}

AI RESOLUTION ATTEMPTED
========================
{state['ai_response']}

USER FEEDBACK
=============
{state.get('user_feedback', 'User indicated the AI resolution did not resolve the issue.')}

Please generate a structured escalation report with these sections:
1. EXECUTIVE SUMMARY (2-3 sentences)
2. ISSUE DETAILS (technical breakdown)
3. AI RESOLUTION ATTEMPTED (what was tried)
4. LIKELY ROOT CAUSE (consultant hypothesis)
5. RECOMMENDED NEXT STEPS (specific SAP actions for consultant)
6. ESTIMATED EFFORT & PRIORITY"""

        response = llm.invoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ])
        state["escalation_summary"] = response.content.strip()
    except Exception as e:
        state["escalation_summary"] = (
            f"ESCALATION REPORT\n"
            f"=================\n"
            f"Ticket    : {state['ticket_number']}\n"
            f"User      : {state['user_name']}\n"
            f"Category  : {state['category']} / {state['subcategory']}\n"
            f"Priority  : {state['priority']}\n"
            f"Confidence: {state['ai_confidence']:.0%}\n\n"
            f"Issue:\n{state['issue_text']}\n\n"
            f"AI resolution was attempted but did not resolve the issue.\n"
            f"Requires SAP MM consultant review.\n\n"
            f"(Auto-generated — LLM error: {e})"
        )

    state["escalated"] = True
    return state


# ──────────────────────────────────────────────────────────────────────────────
# Agent 6 – Ticket Summarization
# ──────────────────────────────────────────────────────────────────────────────
def summarization_agent(state: TicketState) -> TicketState:
    """Produce a concise professional summary of the entire ticket lifecycle."""
    outcome = "Successfully resolved by AI assistant" if state.get("next_step") == "close" else "Escalated to SAP MM consultant"

    try:
        llm = get_llm(temperature=0.2)
        user_prompt = f"""Write a concise professional ticket closure summary (4-5 sentences):

Ticket    : {state['ticket_number']}
User      : {state['user_name']}
Issue     : {state['issue_text']}
Category  : {state['category']} / {state['subcategory']}
Priority  : {state['priority']}
AI Confidence: {state['ai_confidence']:.0%}
Similar Tickets Used: {state['similar_ticket_count']}
Outcome   : {outcome}
User Feedback: {state.get('user_feedback', 'N/A')}

Include: what the issue was, how it was handled, the outcome, and any notes for future reference."""

        response = llm.invoke([
            SystemMessage(content="You are an SAP MM support ticket summarizer. Write professional, concise summaries."),
            HumanMessage(content=user_prompt),
        ])
        state["ticket_summary"] = response.content.strip()
    except Exception as e:
        state["ticket_summary"] = (
            f"Ticket {state['ticket_number']} reported a {state['category']} issue "
            f"({state['subcategory']}). AI assistance was provided with {state['ai_confidence']:.0%} confidence "
            f"using {state['similar_ticket_count']} similar historical cases. "
            f"Outcome: {outcome}."
        )

    return state


# ──────────────────────────────────────────────────────────────────────────────
# Router
# ──────────────────────────────────────────────────────────────────────────────
def route_after_feedback(state: TicketState) -> Literal["escalation_agent", "summarization_agent"]:
    if state.get("next_step") == "close":
        return "summarization_agent"
    return "escalation_agent"


# ──────────────────────────────────────────────────────────────────────────────
# Build LangGraph workflows
# ──────────────────────────────────────────────────────────────────────────────
def build_workflow():
    # Workflow 1: classification → retrieval → resolution → END (waits for UI feedback)
    wf1 = StateGraph(TicketState)
    wf1.add_node("classification_agent", classification_agent)
    wf1.add_node("knowledge_retrieval_agent", knowledge_retrieval_agent)
    wf1.add_node("resolution_agent", resolution_agent)
    wf1.set_entry_point("classification_agent")
    wf1.add_edge("classification_agent", "knowledge_retrieval_agent")
    wf1.add_edge("knowledge_retrieval_agent", "resolution_agent")
    wf1.add_edge("resolution_agent", END)

    # Workflow 2: feedback → route → escalate/close → summarize → END
    wf2 = StateGraph(TicketState)
    wf2.add_node("feedback_agent", feedback_agent)
    wf2.add_node("escalation_agent", escalation_agent)
    wf2.add_node("summarization_agent", summarization_agent)
    wf2.set_entry_point("feedback_agent")
    wf2.add_conditional_edges(
        "feedback_agent",
        route_after_feedback,
        {"escalation_agent": "escalation_agent", "summarization_agent": "summarization_agent"},
    )
    wf2.add_edge("escalation_agent", "summarization_agent")
    wf2.add_edge("summarization_agent", END)

    return wf1.compile(), wf2.compile()


# Compile once at module load
ticket_workflow, post_feedback_workflow = build_workflow()


def run_initial_workflow(ticket_id: int, ticket_number: str,
                         issue_text: str, user_name: str = "User") -> TicketState:
    initial_state: TicketState = {
        "ticket_id": ticket_id,
        "ticket_number": ticket_number,
        "issue_text": issue_text,
        "user_name": user_name,
        "category": "",
        "subcategory": "",
        "priority": "Medium",
        "classification_reasoning": "",
        "retrieved_docs": [],
        "similar_ticket_count": 0,
        "ai_response": "",
        "ai_confidence": 0.0,
        "user_feedback": "",
        "feedback_received": False,
        "escalated": False,
        "escalation_summary": "",
        "ticket_summary": "",
        "next_step": "",
        "error": "",
    }
    return ticket_workflow.invoke(initial_state)


def run_post_feedback_workflow(state: TicketState, user_feedback: str) -> TicketState:
    state["user_feedback"] = user_feedback
    return post_feedback_workflow.invoke(state)
