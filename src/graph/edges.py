"""Conditional edge routing functions for LangGraph workflow."""

import logging

from langgraph.graph import END

from src.graph.state import GraphState

logger = logging.getLogger("graph_edges")


def route_after_triage(state: GraphState) -> str:
    """Routes after triage: ends immediately if document has no AWB pages."""
    if state.get("status") == "rejected" or not state.get("active_awb_pages"):
        logger.info("Triage outcome: Rejected (no AWB pages). Ending workflow.")
        return END
    return "crop"


def route_after_validate(state: GraphState) -> str:
    """
    Routes after validate_node:
    If validation issues exist and correction attempts have not exceeded max cap (2 retries),
    routes back to extract_info_node for targeted self-correction.
    Otherwise, routes to assemble_node.
    """
    has_issues = bool(state.get("validation_issues"))
    attempts = state.get("correction_attempts", 0)

    # Max retries cap = 2 (attempts 1 and 2 trigger self-correction; attempt 3 caps out)
    if has_issues and attempts <= 2:
        logger.info(f"Routing to self-correction loop (attempt {attempts}/2)")
        return "extract"

    logger.info("Validation complete or max retries reached. Routing to assemble.")
    return "assemble"


def route_after_assemble(state: GraphState) -> str:
    """
    Routes after assemble:
    - If status is 'hitl': pauses workflow and yields to operator in REPL (END)
    - If more active AWB pages remain to be processed: loops back to crop for next page (crop)
    - If status is 'completed': transitions directly to persistence (persist)
    """
    status = state.get("status")
    if status == "hitl":
        logger.info("Assembly requires Human-in-the-Loop review. Pausing graph.")
        return END

    if status == "completed":
        return "persist"

    active_pages = state.get("active_awb_pages", [])
    current_idx = state.get("current_page_index", 0)
    if current_idx < len(active_pages):
        return "crop"

    return "persist"
