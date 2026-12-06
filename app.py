import streamlit as st
from streamlit_agraph import agraph, Node, Edge, Config
from core.extractor import extract_text_from_file, format_pages_for_llm
from core.ai_engine import (
    generate_summary,
    generate_concept_map,
    teach_back_chat,
    grade_feynman_explanation,
)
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
        st.session_state.pop("chat_history", None)
        st.session_state.pop("feynman_grade", None)

    pages = st.session_state["pages"]
    formatted_text = st.session_state["formatted_text"]

    if not pages:
        st.error("No readable text found. If this is a scanned PDF, OCR will be needed.")
        st.stop()

    st.success(f"Loaded **{uploaded_file.name}** ({len(pages)} pages)")

    tab_summary, tab_map, tab_teach = st.tabs(
    ["📝 Summary & Citations", "🕸️ Concept Mind Map", "🎓 Teach-Back Tutor"]
)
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


    with tab_teach:
        mode = st.radio(
        "Choose learning mode",
        ["💬 Socratic Tutor Chat", "🧠 Feynman: Grade My Explanation"],
        horizontal=True,
    )

    if mode == "💬 Socratic Tutor Chat":
        if "chat_history" not in st.session_state:
            st.session_state["chat_history"] = [
                {
                    "role": "assistant",
                    "content": "Hi! Tell me which topic from this document you want to learn, or ask me to walk you through it from the beginning.",
                }
            ]

        for msg in st.session_state["chat_history"]:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

        if user_input := st.chat_input("Ask a question or answer the tutor..."):
            st.session_state["chat_history"].append({"role": "user", "content": user_input})
            with st.chat_message("user"):
                st.markdown(user_input)

            with st.chat_message("assistant"):
                with st.spinner("Thinking..."):
                    reply = teach_back_chat(
                        formatted_text, st.session_state["chat_history"][:-1], user_input
                    )
                st.markdown(reply)
            st.session_state["chat_history"].append({"role": "assistant", "content": reply})

    else:
        topic = st.text_input(
            "Topic you are explaining",
            placeholder="e.g., What is Numerical Analysis? or Mean Value Theorem",
        )
        explanation = st.text_area(
            "Explain it in your own words (pretend you're teaching a classmate):",
            height=140,
        )

        if st.button("Grade My Explanation", type="primary"):
            if not topic.strip() or not explanation.strip():
                st.warning("Please enter both a topic and your explanation.")
            else:
                with st.spinner("Comparing your explanation against the document..."):
                    grade = grade_feynman_explanation(formatted_text, topic, explanation)
                st.session_state["feynman_grade"] = grade

        if "feynman_grade" in st.session_state:
            g = st.session_state["feynman_grade"]
            st.metric("Understanding Score", f"{g.score} / 10")
            st.caption(f"Source pages: {', '.join(f'Page {p}' for p in g.source_pages)}")

            col1, col2 = st.columns(2)
            with col1:
                st.success("**What you got right**")
                for item in g.what_you_got_right:
                    st.markdown(f"- {item}")
            with col2:
                st.warning("**Missing or inaccurate**")
                for item in g.missing_or_inaccurate:
                    st.markdown(f"- {item}")

            st.info(f"**Follow-up question:** {g.follow_up_question}")