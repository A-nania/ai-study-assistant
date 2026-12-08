
"""Concept Mind Map page."""

import streamlit as st

from streamlit_agraph import Config, Edge, Node, agraph

from ai import generate_concept_map
from ui import render_page_header


def _generate_safely(formatted_text: str) -> bool:
    """Generate a new map without overwriting a successful map on failure."""
    try:
        with st.spinner("Building your concept map..."):
            new_map = generate_concept_map(formatted_text)

        st.session_state["concept_map"] = new_map
        st.session_state.pop("concept_map_generation_error", None)
        st.session_state["graph_reset_count"] = 0

        return True

    except Exception as err:
        st.session_state["concept_map_generation_error"] = str(err)

        st.error(
            "Concept map generation failed. "
            "Your previous successful map has been preserved."
        )

        st.caption(str(err))
        return False


def render(doc_hash: str, formatted_text: str):
    """Render the interactive concept map."""
    render_page_header(
        "Concept Mind Map",
        "Explore how key concepts connect. Drag nodes, scroll to zoom, "
        "or reset the layout anytime.",
        doc_loaded=True,
    )

    st.session_state.setdefault("graph_reset_count", 0)

    has_map = "concept_map" in st.session_state

    col_generate, col_reset, _ = st.columns([1.6, 1.2, 1.8])

    with col_generate:
        if st.button(
            "Regenerate Concept Map" if has_map else "Generate Concept Map",
            icon=":material/hub:",
            type="primary",
            use_container_width=True,
        ):
            if _generate_safely(formatted_text):
                st.rerun()

    with col_reset:
        if has_map:
            if st.button(
                "Reset View",
                icon=":material/refresh:",
                use_container_width=True,
            ):
                st.session_state["graph_reset_count"] += 1
                st.rerun()

    if "concept_map_generation_error" in st.session_state:
        st.warning(
            "The latest generation attempt failed. "
            "You can retry without uploading your document again."
        )

        if st.button(
            "Retry Generation",
            key="retry_concept_map",
            icon=":material/replay:",
        ):
            if _generate_safely(formatted_text):
                st.rerun()

    if "concept_map" not in st.session_state:
        st.info(
            "Generate a concept map to explore your document visually."
        )
        return

    cmap = st.session_state["concept_map"]

    color_map = {
        "core": "#578BFA",
        "method": "#22C55E",
        "application": "#F59E0B",
    }

    valid_ids = {node.id for node in cmap.nodes}

    nodes = [
        Node(
            id=node.id,
            label=node.label,
            size=24,
            shape="dot",
            color=color_map.get(node.group, "#578BFA"),
            font={"color": "#F1F5F9", "size": 14},
        )
        for node in cmap.nodes
    ]

    edges = [
        Edge(
            source=edge.source,
            target=edge.target,
            # Keep relationship text in the list below. Long edge labels
            # overlap nodes in dense maps, so expose the relation as a tooltip.
            label="",
            title=edge.relation,
            color={"color": "#52647D", "highlight": "#789EFF"},
            width=1.5,
        )
        for edge in cmap.edges
        if edge.source in valid_ids and edge.target in valid_ids
    ]

    st.markdown("#### Concept network")
    st.caption(
        "Blue: Core concept  ·  Green: Method  ·  Orange: Application. "
        "Hover over a connection to inspect its relationship."
    )

    reset_nudge = (
        st.session_state["graph_reset_count"] % 2
    ) * 0.001

    agraph(
        nodes=nodes,
        edges=edges,
        config=Config(
            width="100%",
            height=520,
            directed=True,
            physics=True,
            hierarchical=False,
            nodeHighlightBehavior=True,
            node={"borderWidth": 0, "borderWidthSelected": 2},
            edges={"smooth": {"type": "dynamic", "roundness": 0.35}},
            interaction={"hover": True, "navigationButtons": True, "keyboard": True},
            physics_options={
                "barnesHut": {
                    "gravitationalConstant": -4200,
                    "centralGravity": 0.12,
                    "springLength": 220,
                    "springConstant": 0.035,
                    "avoidOverlap": 0.8,
                },
                "stabilization": {"iterations": 250, "fit": True},
            },
            timestep=0.5 + reset_nudge,
        ),
    )

    with st.expander("View Concept Relationships List"):
        label_lookup = {
            node.id: node.label
            for node in cmap.nodes
        }

        valid_edges = [
            edge
            for edge in cmap.edges
            if edge.source in valid_ids and edge.target in valid_ids
        ]

        if not valid_edges:
            st.info("No relationships were returned for this map.")

        for edge in valid_edges:
            st.markdown(
                f"- **{label_lookup[edge.source]}** "
                f"→ *{edge.relation}* → "
                f"**{label_lookup[edge.target]}**"
            )
