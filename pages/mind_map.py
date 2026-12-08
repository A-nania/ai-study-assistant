"""Concept Mind Map page: clean knowledge graph with reset controls and concept details."""

import streamlit as st
from streamlit_agraph import Config, Edge, Node, agraph
from ai import generate_concept_map
from ui import render_page_header


@st.cache_data(show_spinner=False)
def _cached_concept_map(doc_hash: str, formatted_text: str):
    return generate_concept_map(formatted_text)


def render(doc_hash: str, formatted_text: str):
    """Renders the Concept Mind Map view."""
    render_page_header(
        "Concept Mind Map",
        "Explore how key concepts connect. Drag nodes, scroll to zoom, or reset the layout anytime.",
        doc_loaded=True,
    )

    if "graph_reset_count" not in st.session_state:
        st.session_state["graph_reset_count"] = 0

    c1, c2, _ = st.columns([1.4, 1, 2])
    with c1:
        gen_btn = st.button(
            "Generate Concept Mind Map",
            icon=":material/hub:",
            type="primary",
            use_container_width=True,
        )
    with c2:
        if "concept_map" in st.session_state:
            if st.button("Reset View", icon=":material/refresh:", use_container_width=True):
                st.session_state["graph_reset_count"] += 1
                st.rerun()

    if gen_btn or "concept_map" in st.session_state:
        if "concept_map" not in st.session_state:
            try:
                with st.spinner("Building interactive concept graph..."):
                    st.session_state["concept_map"] = _cached_concept_map(doc_hash, formatted_text)
            except Exception as err:
                st.error(f"Mind map generation failed: {err}")
                return
            # Rerun so the "Reset View" button (rendered above) appears right away
            st.rerun()

        cmap = st.session_state["concept_map"]
        color_map = {"core": "#578BFA", "method": "#22C55E", "application": "#F59E0B"}
        valid_ids = {n.id for n in cmap.nodes}

        nodes = [
            Node(
                id=n.id,
                label=n.label,
                size=24,
                shape="dot",
                color=color_map.get(n.group, "#578BFA"),
                font={"color": "#F1F5F9", "size": 14},
            )
            for n in cmap.nodes
        ]
        edges = [
            Edge(
                source=e.source,
                target=e.target,
                label=e.relation,
                color="#64748B",
                font={"color": "#94A3B8", "size": 11, "align": "middle"},
            )
            for e in cmap.edges
            if e.source in valid_ids and e.target in valid_ids
        ]

        st.caption("Blue: Core Concept \u00b7 Green: Method \u00b7 Orange: Application")
        # agraph() has no `key` argument, so Reset View nudges a harmless physics value.
        # The changed config makes Streamlit rebuild the component with a fresh layout.
        reset_nudge = (st.session_state["graph_reset_count"] % 2) * 0.001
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
                timestep=0.5 + reset_nudge,
            ),
        )

        # Readable concept & relationship breakdown below the graph
        with st.expander("View Concept Relationships List", expanded=False):
            label_lookup = {n.id: n.label for n in cmap.nodes}
            for e in cmap.edges:
                if e.source in valid_ids and e.target in valid_ids:
                    st.markdown(
                        f"- **{label_lookup[e.source]}** -> *{e.relation}* -> **{label_lookup[e.target]}**"
                    )