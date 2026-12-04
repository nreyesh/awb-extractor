# Understanding AI Agents: Deep Dive into the Air Waybill (AWB) Extractor

An educational guide to understanding **Agentic AI Behaviors, Design Patterns, and Implementation** using this codebase as a concrete real-world example.

---

## 1. What Makes an AI System an "Agent"?

A conventional Large Language Model (LLM) interaction is stateless, passive, and single-shot:
$$\text{Prompt (Input)} \longrightarrow \text{LLM} \longrightarrow \text{Text (Output)}$$

In contrast, an **Autonomous AI Agent** operates in an environment through continuous feedback loops:
1. **State & Working Memory:** Retains multi-step context, partial findings, and execution history.
2. **Perception & Sensors:** Ingests raw inputs and distills them into relevant signals (e.g., Computer Vision, Document Rendering).
3. **Decoupled Tools:** Invokes specialized external systems (APIs, mathematical validators, microservices) rather than hallucinating deterministic calculations.
4. **Deliberation & State Machines:** Follows governed paths of reasoning, branching, and backtracking (e.g., via LangGraph).
5. **Critique & Self-Correction (Reflection):** Inspects its own outputs against ground-truth constraints and adjusts its actions.
6. **Human-in-the-Loop (HITL) Governance:** Yields control to human operators when encountering ambiguity or missing information instead of guessing.

---

## 2. High-Level Architecture

The system implements a dual-process architecture combining a **FastMCP (Model Context Protocol) tool server** with a **LangGraph state machine orchestrator**:

```mermaid
flowchart TD
    User([User via Web Dashboard / Ingestion API]) -->|Upload Document| Triage["triage_node\n(FastMCP / YOLO Layout)"]
    Triage -->|Is Valid AWB?| EdgeTriage{AWB Detected?}
    EdgeTriage -->|No| Rejected([End: Rejected])
    EdgeTriage -->|Yes| Crop["crop_node\n(Pillow Physical Cropping)"]
    Crop --> Extract["extract_info_node\n(Gemini Flash Multimodal)"]
    Extract --> Validate["validate_node\n(FastMCP / IATA Rules)"]
    Validate --> EdgeVal{Valid Modulo-7?}
    EdgeVal -->|Invalid & Retries <= 2| Extract
    EdgeVal -->|Valid or Max Retries| Assemble["assemble_node\n(Completeness Assessment)"]
    Assemble --> EdgeAssemble{Missing Fields?}
    EdgeAssemble -->|Yes| HITL["Side-by-Side Web Split Review\n(Human-in-the-Loop Review)"]
    HITL --> Persist["persist_node\n(Consolidated JSON)"]
    EdgeAssemble -->|No| Persist
    Persist --> Output([Final Output File])
```

---

## 3. Deep Dive: Codebase Components & Agent Roles

### A. Working Memory: The Agent State
* **File:** [`src/graph/state.py`](../src/graph/state.py)
* **Symbol:** [`GraphState`](../src/graph/state.py#L6-L44)

In LangGraph, state acts as the agent's shared blackboard across execution nodes.

```python
class GraphState(TypedDict, total=False):
    document_path: str
    document_name: str
    total_pages: int
    page_images: list[str]
    page_classifications: list[dict[str, Any]]
    active_awb_pages: list[int]
    current_page_index: int
    cropped_snippets: dict[str, str]
    raw_extractions: dict[int, dict[str, Any]]
    validated_waybills: list[dict[str, Any]]
    missing_mandatory_fields: list[dict[str, Any]]
    validation_issues: list[dict[str, Any]]
    correction_attempts: int
    status: str
    output_file_path: str | None
    output_dir: str | None
```

> **Agent Lesson:** Keeping state strictly typed and structured prevents context drift across long-running, multi-step agent executions.

---

### B. Decoupled Tooling: FastMCP Microservice
* **Server File:** [`src/server/mcp_server.py`](../src/server/mcp_server.py)
* **Client Adapter:** [`src/services/mcp_client.py`](../src/services/mcp_client.py#L72-L139)
* **Layout Classifier:** [`src/server/tools/classifier.py`](../src/server/tools/classifier.py)
* **Domain Validator:** [`src/server/tools/validator.py`](../src/server/tools/validator.py)

Rather than embedding heavy computer vision models or rigid validation logic directly in the agent's prompts, external tools are served via the **Model Context Protocol (MCP)** using `FastMCP`:

1. [`classify_document_pages`](../src/server/mcp_server.py#L23-L30): Uses a custom YOLO model ([`LayoutDetector`](../src/server/tools/classifier.py#L13-L91)) to detect layout sections per page. A page is classified as an AWB only if at least 5 sections are detected with $\ge 85\%$ confidence.
2. [`validate_awb_section`](../src/server/mcp_server.py#L32-L41): Enforces strict Pydantic schemas and IATA rules against extracted dictionaries.

> **Agent Lesson:** Decoupling tools into an independent microservice allows tools to be versioned, scaled, and tested independently of the orchestration framework.

---

### C. Perception & Attention Distillation (Cropping)
* **Renderer:** [`PDFRenderer`](../src/services/pdf_renderer.py#L10-L49)
* **Cropper:** [`DocumentCropper`](../src/services/cropper.py#L10-L71)

Submitting an entire high-resolution document page to a vision LLM often leads to hallucinations, missed fine print, and high token usage. The agent focuses its sensory perception:
1. `PDFRenderer` rasterizes PDF pages into 150 DPI PNGs.
2. `DocumentCropper` takes normalized bounding boxes (`[x_min, y_min, x_max, y_max]`) from YOLO classification and physically crops only the header/info region.

> **Agent Lesson:** Sensory distillation directs the model's focus to the relevant sub-problem, dramatically increasing extraction precision.

---

### D. Cognitive Orchestration: The LangGraph State Machine
* **Graph Builder:** [`create_awb_graph`](../src/graph/workflow.py#L25-L73) in [`src/graph/workflow.py`](../src/graph/workflow.py)
* **Routing Edges:** [`src/graph/edges.py`](../src/graph/edges.py)

LangGraph defines how the agent transitions between states:

```python
builder.add_node("triage", triage_node)
builder.add_node("crop", crop_node)
builder.add_node("extract", extract_info_node)
builder.add_node("validate", validate_node)
builder.add_node("assemble", assemble_node)
builder.add_node("persist", persist_node)

builder.set_entry_point("triage")
```

#### Routing Logic:
* [`route_after_triage`](../src/graph/edges.py#L12-L18): If no valid AWB pages exist, routes immediately to `END` to conserve compute.
* [`route_after_validate`](../src/graph/edges.py#L20-L37): If validation issues exist and retries $\le 2$, loops back to `extract` for self-correction. Otherwise advances to `assemble`.
* [`route_after_assemble`](../src/graph/edges.py#L39-L60): If mandatory fields are missing, pauses the graph (`status == "hitl"`). If more pages remain, loops to `crop`. If finished, routes to `persist`.

---

### E. Node Behaviors (Action & Reflection)
* **File:** [`src/graph/nodes.py`](../src/graph/nodes.py)

Each node is a specialized agent step:
* [`triage_node`](../src/graph/nodes.py#L145-L185): Renders pages and classifies document structure.
* [`crop_node`](../src/graph/nodes.py#L187-L228): Produces localized image snippets.
* [`extract_info_node`](../src/graph/nodes.py#L230-L267): Prompts Gemini Flash multimodal model to transcribe structured fields.
* [`validate_node`](../src/graph/nodes.py#L270-L387): Checks mathematical validity (IATA Modulo-7) and format constraints.
* [`assemble_node`](../src/graph/nodes.py#L403-L454): Verifies completeness across all pages.
* [`persist_node`](../src/graph/nodes.py#L505-L570): Outputs the consolidated JSON file.

---

### F. The Self-Correction (Reflection) Pattern
* **Validation Formula:** [`validate_iata_awb_number`](../src/models/validation.py#L50-L79)
* **Context Formatter:** [`format_validation_error_context`](../src/models/validation.py#L21-L48)
* **Re-prompting:** [`extract_info_with_llm`](../src/graph/nodes.py#L30-L142)

The IATA check-digit algorithm requires:
$$\text{Check Digit} = (\text{First 7 Digits}) \pmod 7$$

When an extraction fails this check:
1. `validate_node` captures the discrepancy as a [`ValidationIssue`](../src/models/validation.py#L9-L19).
2. `route_after_validate` triggers a self-correction retry.
3. `extract_info_with_llm` appends the exact error to the LLM prompt:
   ```text
   CRITICAL SELF-CORRECTION NOTICE:
   The previous extraction failed validation with the following error:
   - Field 'awb_number': attempted value '12345678'. Error: Modulo-7 check digit mismatch...
   Please carefully inspect the image to correct these specific discrepancies.
   ```
4. The LLM re-inspects the image with targeted awareness, correcting potential OCR misreads.

---

### G. Human-in-the-Loop (HITL) Governance
* **File:** [`src/web/routers/review.py`](../src/web/routers/review.py)
* **Symbol:** [`submit_review`](../src/web/routers/review.py) & [`validate_field`](../src/web/routers/review.py)

When autonomous attempts cannot recover missing or obscured data:
1. `assemble_node` identifies incomplete mandatory fields and sets `status = "hitl"`.
2. The job queue pauses the document with status `needs_review` and creates an active review session in SQLite.
3. The operator opens the **Side-by-Side Split Review Modal** in the Web UI:
   - Left: zoomable/pannable Pillow crop snippet and full-page viewport.
   - Right: editable form highlighting missing fields.
4. Each entry is validated live (<200ms debounce) via `POST /api/jobs/{job_id}/validate-field`.
5. Upon operator approval, `POST /api/jobs/{job_id}/review` invokes [`apply_hitl_injection`](../src/graph/nodes.py#L456-L503), sets status to `completed`, marks the session resolved, and persists the final consolidated JSON artifact.

---

## 4. Key Agent Architectural Principles Illustrated

1. **Stateful Coordination:** State graphs prevent hallucinated control flow and provide deterministic bounds on agent behavior.
2. **Ground Truth Verification:** Probabilistic models are paired with deterministic checkers to guarantee data integrity.
3. **Bounded Retries:** Self-correction loops are always capped to prevent infinite loops.
4. **Graceful Human Escalation:** The agent knows its limits and asks for clarification when confidence criteria are not met.
