# Handoff Document: Air Waybill (AWB) Agentic Workflow

## Context & Goal
The user is building a local-first, cloud-ready agentic workflow to transcribe logistics Air Waybills (AWBs). The project is a practical application of concepts from Michael Albada's *Building Applications with AI Agents*. The design phase is complete, and a shared understanding of the architecture has been reached. The next phase is implementation.

## Architectural Blueprint Summary
*   **Dev Environment:** Python managed via `uv`. 
*   **Interface:** Local Web UI Platform (`uv run awb-web`) supporting drag-and-drop batch ingestion and real-time SSE streaming.
*   **Orchestration:** LangGraph with a Parallel Fan-Out/Fan-In map-reduce pattern for document sections.
*   **LLM:** Gemini 3.5/3.6 Flash-Lite using Context Caching (1-to-1 document lifecycle).
*   **Tools Engine:** FastMCP running as a standalone local HTTP server (dual-process microservice via `streamable-http`).
*   **Observability:** LangSmith for visual tracing (no heavy terminal logs).

## Core Logic Flow
1.  **Triage:** FastMCP exposes a YOLO layout analysis tool. Agent sends doc; YOLO returns bounding boxes for AWB sections (Header, Routing, Charges). Rejects gracefully if no AWB is found.
2.  **Agent-Side Cropping:** Agent physically crops the local document based on YOLO coordinates to minimize network payloads and spatial hallucinations.
3.  **Parallel Extraction:** LangGraph spawns parallel nodes for each detected section. Snippets are sent to Gemini.
4.  **Self-Correction:** FastMCP tools enforce strict Pydantic schemas (IATA domain rules). Validation failures trigger an automatic LangGraph self-correction loop.
5.  **Partial Assembly & Human-in-the-Loop:** Fan-In node merges the JSON. If fields are missing, the document transitions to `needs_review`, opening a side-by-side visual split viewer in the Web UI for manual user verification and injection before finalizing.
6.  **Persistence:** Structured JSON is saved locally (e.g., `./output/<document_name>/awb_01.json`).

## Next Session Focus
The next session should focus on scaffolding the project and building the Phase 1 prototype. 
1. Initialize the `uv` environment and install dependencies (`langgraph`, `langchain-google-genai`, `fastmcp`, `langchain-mcp-adapters`, `pillow`).
2. Scaffold the FastMCP server with a mock YOLO tool and strict Pydantic models for AWB sections.
3. Build the LangGraph state schema and the parallel extraction nodes.
4. Wire the interactive CLI REPL.

## Suggested Skills
The next agent should call the Skill tool to retrieve best practices and code templates for the following:
*   `fastmcp_server_setup` (Focus on `streamable-http` transport and strict Pydantic tool registration)
*   `langgraph_dynamic_routing` (Focus on the `Send` API for Map-Reduce fan-out patterns)
*   `gemini_context_caching` (Focus on uploading and querying cached documents via `langchain-google-genai`)
*   `uv_environment_management` 

## Security Note
Ensure all API keys (`GEMINI_API_KEY`, `LANGSMITH_API_KEY`) are managed exclusively via a local `.env` file and added to `.gitignore`. Do not hardcode any credentials in the Python scripts.