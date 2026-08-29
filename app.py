import json
import os
import uuid
import streamlit as st
from graph import create_graph
from models import AuditEntry

# Page Configuration
st.set_page_config(
    page_title="Customer Churn Risk HITL Dashboard",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom Styling
st.markdown("""
<style>
    /* Metric & Card Custom Styling */
    .stApp {
        background-color: #0e1117;
        color: #e0e6ed;
    }
    .action-card {
        background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%);
        border: 1px solid #334155;
        border-radius: 12px;
        padding: 24px;
        box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.3);
        margin-bottom: 20px;
    }
    .badge-high-risk {
        background-color: #7f1d1d;
        color: #fca5a5;
        padding: 4px 12px;
        border-radius: 20px;
        font-weight: 600;
        font-size: 0.85rem;
    }
    .badge-low-risk {
        background-color: #064e3b;
        color: #6ee7b7;
        padding: 4px 12px;
        border-radius: 20px;
        font-weight: 600;
        font-size: 0.85rem;
    }
    .reasoning-box {
        background-color: #1e293b;
        border-left: 4px solid #3b82f6;
        padding: 12px 16px;
        border-radius: 4px;
        margin-top: 10px;
        font-style: italic;
    }
    .status-interrupted {
        color: #fbbf24;
        font-weight: bold;
    }
    .status-completed {
        color: #34d399;
        font-weight: bold;
    }
</style>
""", unsafe_allow_html=True)

# Initialize Session State
if "graph" not in st.session_state:
    st.session_state.graph = create_graph()

if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())[:8]

if "current_customer" not in st.session_state:
    st.session_state.current_customer = "CUST001"

# Sidebar Setup
st.sidebar.title("🛡️ HITL Control Panel")
st.sidebar.markdown("---")

reviewer_id = st.sidebar.text_input("Reviewer ID", value="operator_01")
thread_id_input = st.sidebar.text_input("Session Thread ID", value=st.session_state.thread_id)

if thread_id_input != st.session_state.thread_id:
    st.session_state.thread_id = thread_id_input

config = {"configurable": {"thread_id": st.session_state.thread_id}}

st.sidebar.markdown("### 🧪 Launch Evaluation Scenarios")
scenario = st.sidebar.radio(
    "Select Churn Assessment Scenario:",
    [
        "Scenario 1: High-Risk Policy Override (increase_credit_limit, Conf: 0.96)",
        "Scenario 2: Low-Risk Auto-Execute (send_email, Conf: 0.92)",
        "Scenario 3: Low-Risk Escalation (send_email, Conf: 0.82)",
        "Custom Customer Input"
    ]
)

custom_cust_id = "CUST001"
custom_action = "send_email"
custom_conf = 0.90
custom_reason = "Standard churn risk evaluation."

if scenario == "Custom Customer Input":
    custom_cust_id = st.sidebar.text_input("Customer ID", value="CUST999")
    custom_action = st.sidebar.selectbox("Proposed Action", ["send_email", "increase_credit_limit", "offer_discount"])
    custom_conf = st.sidebar.slider("Confidence Score", 0.0, 1.0, 0.90, 0.01)
    custom_reason = st.sidebar.text_area("Reasoning", value="Custom risk assessment reasoning.")

if st.sidebar.button("🚀 Start / Reset Workflow", use_container_width=True):
    # Prepare input state
    st.session_state.thread_id = str(uuid.uuid4())[:8]
    config = {"configurable": {"thread_id": st.session_state.thread_id}}
    
    if "Scenario 1" in scenario:
        input_state = {"customer_id": "CUST001", "scenario_preset": "high_risk_policy"}
    elif "Scenario 2" in scenario:
        input_state = {"customer_id": "CUST002", "scenario_preset": "low_risk_auto"}
    elif "Scenario 3" in scenario:
        input_state = {"customer_id": "CUST003", "scenario_preset": "low_risk_escalate"}
    else:
        input_state = {
            "customer_id": custom_cust_id,
            "proposed_action": custom_action,
            "confidence_score": custom_conf,
            "reasoning": custom_reason,
            "scenario_preset": "custom"
        }
    
    # Run graph until interrupt or completion
    for _ in st.session_state.graph.stream(input_state, config):
        pass
    st.rerun()

st.sidebar.markdown("---")
if st.sidebar.button("🔄 Refresh View", use_container_width=True):
    st.rerun()

# Main Application Body
st.title("⚡ Churn Risk Assessment & HITL Workflow")
st.markdown("Automated Churn Evaluation with Human-in-the-Loop Approval & Policy Overrides")

# Fetch Graph State
current_state = st.session_state.graph.get_state(config)
state_values = current_state.values or {}
is_interrupted = bool(current_state.next and current_state.next[0] == "execute_high_risk_action")

col_a, col_b, col_c = st.columns(3)
with col_a:
    st.metric("Current Thread ID", st.session_state.thread_id)
with col_b:
    status_text = "⏸️ Pending Human Approval" if is_interrupted else ("✅ Completed" if state_values else "🏁 Ready / Idle")
    st.metric("Workflow Status", status_text)
with col_c:
    customer_id = state_values.get("customer_id", "N/A")
    st.metric("Customer ID", customer_id)

st.markdown("---")

# Render Active Pending Card if Interrupted
if is_interrupted:
    st.subheader("⚠️ Pending Review Required (Human-in-the-Loop)")
    
    action = state_values.get("proposed_action", "N/A")
    confidence = state_values.get("confidence_score", 0.0)
    reasoning = state_values.get("reasoning", "No reasoning provided.")
    
    is_high_risk_action = action == "increase_credit_limit"
    risk_badge = '<span class="badge-high-risk">HIGH RISK POLICY</span>' if is_high_risk_action else '<span class="badge-low-risk">LOW CONFIDENCE ESCALATION</span>'
    
    st.markdown(f"""
    <div class="action-card">
        <h3>Action Review Card {risk_badge}</h3>
        <p><strong>Customer ID:</strong> <code>{customer_id}</code></p>
        <p><strong>Agent Proposed Action:</strong> <span style="font-size:1.2rem; font-weight:bold; color:#60a5fa;">{action}</span></p>
        <p><strong>Agent Confidence Score:</strong> <span style="font-size:1.2rem; font-weight:bold;">{confidence:.2f}</span> / 1.00</p>
        <div class="reasoning-box">
            <strong>Reasoning:</strong> {reasoning}
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    # Progress bar for confidence score
    st.progress(float(confidence), text=f"LLM Confidence Score: {confidence * 100:.1f}%")
    
    st.markdown("#### 🎯 Human Decision Operator Options")
    
    tab_approve, tab_reject, tab_edit = st.tabs(["✅ Approve Action", "❌ Reject Action", "✏️ Edit & Approve"])
    
    with tab_approve:
        st.write("Approve the agent's proposed action exactly as suggested.")
        if st.button("👍 Confirm Approval", type="primary", use_container_width=True):
            st.session_state.graph.update_state(
                config,
                {"human_decision": "approve", "reviewer_id": reviewer_id}
            )
            st.session_state.graph.invoke(None, config)
            st.success(f"Action '{action}' approved successfully!")
            st.rerun()

    with tab_reject:
        st.write("Reject and abort the agent's proposed action.")
        if st.button("🚫 Confirm Rejection", type="secondary", use_container_width=True):
            st.session_state.graph.update_state(
                config,
                {"human_decision": "reject", "reviewer_id": reviewer_id}
            )
            st.session_state.graph.invoke(None, config)
            st.warning(f"Action '{action}' rejected and aborted.")
            st.rerun()

    with tab_edit:
        st.write("Modify the proposed action before execution.")
        edited_action_input = st.text_input("New / Edited Action", value=action)
        if st.button("💾 Save Edit & Execute", use_container_width=True):
            st.session_state.graph.update_state(
                config,
                {
                    "human_decision": "edit",
                    "edited_action": edited_action_input,
                    "proposed_action": edited_action_input,
                    "reviewer_id": reviewer_id
                }
            )
            st.session_state.graph.invoke(None, config)
            st.success(f"Action edited to '{edited_action_input}' and executed!")
            st.rerun()

elif state_values:
    st.subheader("🎉 Workflow Execution Summary")
    exec_status = state_values.get("execution_status", "Done")
    st.info(f"**Execution Result:** {exec_status}")
    
    with st.expander("🔍 View Complete Graph State", expanded=True):
        st.json(state_values)

else:
    st.info("👈 Select a scenario from the sidebar and click **'🚀 Start / Reset Workflow'** to execute.")

st.markdown("---")

# Audit Log Tab & Display
st.subheader("📜 Audit Trail History (`audit_log.json`)")

if os.path.exists("audit_log.json"):
    try:
        with open("audit_log.json", "r", encoding="utf-8") as f:
            logs = json.load(f)
        if logs:
            st.dataframe(logs, use_container_width=True)
            with st.expander("📄 View Raw JSON Audit Log"):
                st.json(logs)
        else:
            st.write("No audit entries logged yet.")
    except Exception as e:
        st.error(f"Error loading audit_log.json: {e}")
else:
    st.write("`audit_log.json` not found.")
