from typing import TypedDict, Optional
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver

from models import AuditEntry, append_audit_log


class GraphState(TypedDict):
    customer_id: str
    proposed_action: str
    confidence_score: float
    reasoning: str
    human_decision: Optional[str]
    reviewer_id: Optional[str]
    edited_action: Optional[str]
    execution_status: Optional[str]
    scenario_preset: Optional[str]


def evaluate_customer(state: GraphState) -> dict:
    """Agent node that evaluates churn risk and proposes an action with confidence score and reasoning."""
    preset = state.get("scenario_preset")
    
    if preset == "high_risk_policy":
        proposed_action = "increase_credit_limit"
        confidence_score = 0.96
        reasoning = "Customer has high churn probability. Increasing credit limit by $20,000 may improve retention."
    elif preset == "low_risk_auto":
        proposed_action = "send_email"
        confidence_score = 0.92
        reasoning = "Customer has moderate churn probability and no high-risk financial action is required."
    elif preset == "low_risk_escalate":
        proposed_action = "send_email"
        confidence_score = 0.82
        reasoning = "Customer has moderate churn probability, but confidence (0.82) is below auto-execute threshold (0.85)."
    else:
        # Fallback to state inputs if provided, or default to input state values
        proposed_action = state.get("proposed_action", "send_email")
        confidence_score = float(state.get("confidence_score", 0.90))
        reasoning = state.get("reasoning", "Evaluated customer churn risk based on recent interaction data.")

    return {
        "customer_id": state.get("customer_id", "CUST001"),
        "proposed_action": proposed_action,
        "confidence_score": confidence_score,
        "reasoning": reasoning,
        "human_decision": state.get("human_decision", None),
        "execution_status": "Evaluated by Agent"
    }


def route_action(state: GraphState) -> str:
    """Conditional edge function applying policy rules and confidence thresholds.
    
    Rule 1 (Policy Override): 'increase_credit_limit' always routes to high-risk human review.
    Rule 2 (Auto-Execute): Low-risk action with confidence >= 0.85 routes to auto-execution.
    Rule 3 (Escalate/Suggest): Confidence < 0.85 routes to high-risk human review.
    """
    action = state.get("proposed_action", "")
    confidence = state.get("confidence_score", 0.0)

    # Rule 1: Policy Override for high-risk action
    if action == "increase_credit_limit":
        return "execute_high_risk_action"
    
    # Rule 2: Auto-Execute for low-risk action with confidence >= 0.85
    if confidence >= 0.85:
        return "execute_low_risk_action"
    
    # Rule 3: Escalate if confidence < 0.85
    return "execute_high_risk_action"


def execute_low_risk_action(state: GraphState) -> dict:
    """Node that automatically executes low-risk, high-confidence actions."""
    action = state.get("proposed_action", "send_email")
    confidence = state.get("confidence_score", 0.0)
    
    audit_entry = AuditEntry(
        agent_id="churn-risk-agent",
        action=action,
        confidence=confidence,
        reviewer_id="system_auto",
        decision="auto_approved"
    )
    append_audit_log(audit_entry)
    
    return {
        "execution_status": f"Auto-executed action: '{action}' (Confidence: {confidence:.2f})"
    }


def execute_high_risk_action(state: GraphState) -> dict:
    """Node executed AFTER human review resume for high-risk or escalated actions."""
    decision = state.get("human_decision", "reject")
    reviewer = state.get("reviewer_id", "operator_01")
    confidence = state.get("confidence_score", 0.0)
    original_action = state.get("proposed_action", "increase_credit_limit")
    
    if decision == "approve":
        final_action = original_action
        status = f"Action '{final_action}' APPROVED and executed by {reviewer}."
    elif decision == "edit":
        final_action = state.get("edited_action", original_action)
        status = f"Action EDITED to '{final_action}' and executed by {reviewer}."
    else:  # reject
        final_action = original_action
        status = f"Action '{original_action}' REJECTED and aborted by {reviewer}."

    audit_entry = AuditEntry(
        agent_id="churn-risk-agent",
        action=final_action,
        confidence=confidence,
        reviewer_id=reviewer,
        decision=decision
    )
    append_audit_log(audit_entry)
    
    return {
        "proposed_action": final_action,
        "execution_status": status
    }


def create_graph():
    """Builds and compiles the HITL StateGraph with MemorySaver checkpointing."""
    builder = StateGraph(GraphState)

    # Add nodes
    builder.add_node("evaluate_customer", evaluate_customer)
    builder.add_node("execute_low_risk_action", execute_low_risk_action)
    builder.add_node("execute_high_risk_action", execute_high_risk_action)

    # Add edges
    builder.add_edge(START, "evaluate_customer")
    
    builder.add_conditional_edges(
        "evaluate_customer",
        route_action,
        {
            "execute_low_risk_action": "execute_low_risk_action",
            "execute_high_risk_action": "execute_high_risk_action"
        }
    )
    
    builder.add_edge("execute_low_risk_action", END)
    builder.add_edge("execute_high_risk_action", END)

    # Compile with MemorySaver checkpointer & interrupt_before high-risk action
    memory = MemorySaver()
    compiled_graph = builder.compile(
        checkpointer=memory,
        interrupt_before=["execute_high_risk_action"]
    )
    return compiled_graph


# Create singleton graph instance for app import
app_graph = create_graph()
