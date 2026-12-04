"""Compiled LangGraph workflow state machine for Air Waybill transcription."""

import logging
import sqlite3
from pathlib import Path
from typing import Any

import aiosqlite
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.graph import END, StateGraph

from src.graph.edges import (
    route_after_assemble,
    route_after_triage,
    route_after_validate,
)
from src.graph.nodes import (
    assemble_node,
    crop_node,
    extract_info_node,
    persist_node,
    triage_node,
    validate_node,
)
from src.graph.state import GraphState

logger = logging.getLogger("graph_workflow")


def get_sqlite_checkpointer(db_path: str = "./output/checkpoints.db") -> SqliteSaver:
    """Instantiate and initialize the persistent LangGraph SQLite checkpointer."""
    parent = Path(db_path).parent
    parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    saver = SqliteSaver(conn)
    saver.setup()
    return saver


async def get_async_sqlite_checkpointer(
    db_path: str = "./output/checkpoints.db",
) -> AsyncSqliteSaver:
    """Instantiate and initialize the persistent LangGraph Async SQLite checkpointer."""
    parent = Path(db_path).parent
    parent.mkdir(parents=True, exist_ok=True)
    conn = await aiosqlite.connect(db_path)
    saver = AsyncSqliteSaver(conn)
    await saver.setup()
    return saver


def create_awb_graph(checkpointer: Any | None = None):
    """
    Constructs and compiles the LangGraph workflow state machine.

    Args:
        checkpointer: Optional persistence checkpointer (e.g. SqliteSaver).
    """
    builder = StateGraph(GraphState)

    # Register workflow nodes
    builder.add_node("triage", triage_node)
    builder.add_node("crop", crop_node)
    builder.add_node("extract", extract_info_node)
    builder.add_node("validate", validate_node)
    builder.add_node("assemble", assemble_node)
    builder.add_node("persist", persist_node)

    # Set entry point
    builder.set_entry_point("triage")

    # Add edges
    builder.add_conditional_edges(
        "triage",
        route_after_triage,
        {
            "crop": "crop",
            END: END,
        },
    )
    builder.add_edge("crop", "extract")
    builder.add_edge("extract", "validate")
    builder.add_conditional_edges(
        "validate",
        route_after_validate,
        {
            "extract": "extract",
            "assemble": "assemble",
        },
    )
    builder.add_conditional_edges(
        "assemble",
        route_after_assemble,
        {
            "crop": "crop",
            "persist": "persist",
            END: END,
        },
    )
    builder.add_edge("persist", END)

    return builder.compile(checkpointer=checkpointer)
