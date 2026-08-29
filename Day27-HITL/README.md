# Day 27 - Customer Churn Risk Human-in-the-Loop (HITL) System

System for Customer Churn Risk assessment built with **LangGraph**, **Streamlit**, and **Pydantic**. Includes human approval controls (Approve, Reject, Edit), hard policy overrides, and audit logging.

---

## 📌 Features & Architecture

```
Customer Data
      |
      v
Agent Reasoning (evaluate_customer)
      |
      | proposed_action
      | confidence_score
      | reasoning
      v
Confidence Routing + Hard Rules (route_action)
      |
      +-----------------------------+
      |                             |
      | Low-risk (Conf >= 0.85)     | High-risk / Low confidence (< 0.85)
      v                             v
Auto Execute                  Interrupt Graph (MemorySaver Checkpointer)
                                    |
                                    v
                             Streamlit Approval UI
                              /      |      \
                         Approve   Reject    Edit
                            |        |        |
                            +--------+--------+
                                     |
                                     v
                                Resume Graph
                                     |
                                     v
                                 Audit Log (audit_log.json)
```

---

## 🚀 Quick Start Guide

### 1. Install Dependencies

Ensure Python is installed, then install the required packages:

```bash
pip install -r requirements.txt
```

### 2. Run LangGraph Workflow Programmatically

You can run the graph directly in Python:

```python
from graph import create_graph

graph = create_graph()
config = {"configurable": {"thread_id": "session_001"}}

# Execute workflow for a customer
initial_state = {
    "customer_id": "CUST001",
    "scenario_preset": "high_risk_policy" # or low_risk_auto / low_risk_escalate
}

# Run stream or invoke
for event in graph.stream(initial_state, config):
    print("Graph Event:", event)

# Check state (if interrupted before execute_high_risk_action)
state = graph.get_state(config)
if state.next:
    print("Interrupted before:", state.next)
    # Resume with human decision ('approve', 'reject', 'edit')
    graph.update_state(config, {"human_decision": "approve", "reviewer_id": "operator_01"})
    result = graph.invoke(None, config)
    print("Workflow Completed:", result)
```

### 3. Run Streamlit UI Dashboard

Launch the interactive Human-in-the-Loop review dashboard:

```bash
streamlit run app.py
```

---

## ⚙️ Rules & Thresholds

| Rule Type | Scenario / Logic | Action / Target Node |
| :--- | :--- | :--- |
| **Hard Policy Override** | `proposed_action == "increase_credit_limit"` | Forced **Human Review** (`interrupt_before`) |
| **Auto-Execute** | Low-risk action (`send_email`) AND `confidence_score >= 0.85` | `execute_low_risk_action` |
| **Escalation / Suggest** | Low-risk action (`send_email`) AND `confidence_score < 0.85` | Forced **Human Review** (`interrupt_before`) |

---

## 🎮 How to Approve, Reject, and Edit Actions

When a high-risk action or low-confidence suggestion requires review:

1. **Approve**: Click **Confirm Approval** to execute the proposed action.
2. **Reject**: Click **Confirm Rejection** to abort the proposed action.
3. **Edit**: Select the **Edit & Approve** tab, modify the action name/payload, and click **Save Edit & Execute**.

Upon making a decision, the graph is updated via `graph.update_state()` and resumed with `graph.invoke(None, config)`.

---

## 📜 Audit Log File Location

Audit records are saved in `audit_log.json` using Pydantic `AuditEntry` format:

```json
[
  {
    "timestamp": "2026-08-29T16:51:33.441213",
    "agent_id": "churn-risk-agent",
    "action": "increase_credit_limit",
    "confidence": 0.96,
    "reviewer_id": "operator_01",
    "decision": "approve"
  }
]
```

---

## 🧠 Reflection Questions & Answers

### **Câu 1: `interrupt_before` vs `interrupt_after` khi cho con người rewrite retention email?**
- **Trả lời**: Dùng `interrupt_after=["generate_email_node"]` (hoặc `interrupt_before` node theo sau node sinh email).
- **Lý do**: Khi ngắt bằng `interrupt_after` tại node sinh email, email đã được khởi tạo và lưu trong `GraphState`. Human operator có thể đọc nội dung email đó trên Streamlit UI, chỉnh sửa (rewrite) rồi gọi `update_state` để ghi đè email đã chỉnh sửa vào state trước khi invoke tiếp sang routing node. Nếu dùng `interrupt_before` trên node sinh email thì email chưa hề tồn tại trong state để human có thể xem và sửa.

### **Câu 2: Thay đổi UI/UX / Architecture chống Alert Fatigue khi review 500 email/ngày (confidence 0.82 < threshold 0.85)?**
1. **Batch Approval / Grouping (UI/UX)**: Gom các email mẫu cùng nhóm rủi ro vào giao diện duyệt hàng loạt (Single Approve All button).
2. **Dynamic / Contextual Thresholding (Architecture)**: Phân loại email. Với email mẫu không có ưu đãi tài chính, hạ threshold xuống `0.80` cho loại email này.
3. **Model Re-tuning & Active Learning**: Thu thập các quyết định approve của human operator để prompt-tune/finetune LLM score, giúp confidence của mẫu email đạt chuẩn vượt ngưỡng `0.85`.
4. **Queue Sorting & Priority Filtering**: Sắp xếp queue ưu tiên theo mức độ rủi ro/chi phí tài chính lớn trước.

### **Câu 3: Tại sao LLM Overconfidence (0.95) ở `increase_credit_limit` lại nguy hiểm & cách calibrate trước routing?**
- **Vì sao nguy hiểm**: LLM mắc hiện tượng **Overconfidence / Hallucination** (tự tin đưa ra lý do có vẻ thuyết phục dù thông tin thu nhập thực tế của khách hàng bị sai hoặc thiếu). LLM không có khả năng tự kiểm tra dữ liệu thực tế (ground truth) nếu không được kết nối với hệ thống xác thực.
- **Cách Calibrate trước routing**:
  1. **Deterministic Guardrails**: Chạy hàm validation code kiểm tra thu nhập từ CRM/DB (`income_verified == True`).
  2. **Calibrated Score Fusion**: Điểm confidence tổng hợp = `LLM Score * Data Verification Score`. Nếu dữ liệu chưa được xác thực, điểm verification = 0 kéo điểm tổng chìm xuống dưới ngưỡng 0.85, ép buộc qua Human Review.
  3. **Policy Hard Override**: Áp dụng quy tắc tuyệt đối: Mọi hành động `increase_credit_limit` bắt buộc qua Human Review bất kể LLM tự đánh giá confidence bao nhiêu.
