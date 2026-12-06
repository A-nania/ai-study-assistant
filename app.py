import streamlit as st
from streamlit_agraph import agraph, Node, Edge, Config
from core.extractor import extract_text_from_file, format_pages_for_llm
from core.ai_engine import generate_summary, generate_concept_map

st.set_page_config(page_title="AI Study Assistant", page_icon="📚", layout="wide")
st.title("📚 AI Study Assistant")

uploaded_file = st.file_uploader(
    "Upload your study material",
    type=["pdf", "docx", "txt"],
)

if uploaded_file is not None:
    file_id = f"{uploaded_file.name}_{uploaded_file.size}"

    # Only extract and reset cache when a new file is uploaded
    if st.session_state.get("file_id") != file_id:
        with st.spinner("Extracting text..."):
            pages = extract_text_from_file(uploaded_file.name, uploaded_file.read())
        st.session_state["file_id"] = file_id
        st.session_state["pages"] = pages
        st.session_state["formatted_text"] = format_pages_for_llm(pages)
        st.session_state.pop("summary", None)
        st.session_state.pop("concept_map", None)

    pages = st.session_state["pages"]
    formatted_text = st.session_state["formatted_text"]

    if not pages:
        st.error("No readable text found. If this is a scanned PDF, OCR will be needed.")
        st.stop()

    st.success(f"Loaded **{uploaded_file.name}** ({len(pages)} pages)")

    tab_summary, tab_map = st.tabs(["📝 Summary & Citations", "🕸️ Concept Mind Map"])

    with tab_summary:
        if st.button("Generate Study Summary", type="primary") or "summary" in st.session_state:
            if "summary" not in st.session_state:
                with st.spinner("Generating page-cited summary..."):
                    st.session_state["summary"] = generate_summary(formatted_text)

            summary = st.session_state["summary"]
            st.subheader(summary.title)
            st.info(summary.tldr)

            st.markdown("### 🔑 Key Terms")
            for kt in summary.key_terms:
                st.markdown(f"- **{kt.term}** *(Page {kt.source_page})*: {kt.definition}")

            st.markdown("### 📖 Section Takeaways")
            for sec in summary.sections:
                with st.expander(f"{sec.section_title} (Page {sec.source_page})", expanded=True):
                    for bullet in sec.takeaways:
                        st.markdown(f"- {bullet}")

    with tab_map:
        if st.button("Generate Concept Mind Map", type="primary") or "concept_map" in st.session_state:
            if "concept_map" not in st.session_state:
                with st.spinner("Building concept graph..."):
                    st.session_state["concept_map"] = generate_concept_map(formatted_text)

            cmap = st.session_state["concept_map"]
            color_map = {"core": "#3186ff", "method": "#228a49", "application": "#d97706"}
            valid_ids = {n.id for n in cmap.nodes}

            nodes = [
                Node(
                    id=n.id,
                    label=n.label,
                    size=25,
                    color=color_map.get(n.group, "#3186ff"),
                    font={"color": "#ffffff"},
                )
                for n in cmap.nodes
            ]
            edges = [
                Edge(source=e.source, target=e.target, label=e.relation)
                for e in cmap.edges
                if e.source in valid_ids and e.target in valid_ids
            ]

            config = Config(width="100%", height=500, directed=True, physics=True)
            agraph(nodes=nodes, edges=edges, config=config)