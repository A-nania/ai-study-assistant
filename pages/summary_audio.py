"""Summary & Audio page: readable study guide, verified citations, Markdown export, and MP3 recap."""

import html
import streamlit as st
from ai import generate_audio_recap, generate_summary, verify_quote_in_page
from ui import render_page_header


@st.cache_data(show_spinner=False)
def _cached_summary(doc_hash: str, formatted_text: str, pages: list[dict]):
    return generate_summary(formatted_text, pages=pages)


@st.cache_data(show_spinner=False)
def _cached_audio_recap(doc_hash: str, formatted_text: str):
    return generate_audio_recap(formatted_text)


def _summary_to_markdown(summary) -> str:
    """Formats the structured summary into a clean Markdown document for export."""
    lines = [f"# {summary.title}", "", summary.tldr, "", "## Key Terms"]
    for kt in summary.key_terms:
        lines.append(f"- **{kt.term}** (Page {kt.source_page}): {kt.definition}")
    lines.append("\n## Section Takeaways")
    for sec in summary.sections:
        lines.append(f"\n### {sec.section_title} (Page {sec.source_page})")
        for b in sec.takeaways:
            lines.append(f"- {b}")
    return "\n".join(lines)


def render(doc_hash: str, formatted_text: str, pages: list[dict]):
    """Renders the Summary & Audio view."""
    render_page_header(
        "Summary & Audio",
        "Generate a page-cited study guide or listen to a 60-second audio recap.",
        doc_loaded=True,
    )

    col1, col2 = st.columns([1.2, 1])
    with col1:
        gen_sum = st.button(
            "Generate Study Summary",
            icon=":material/auto_awesome:",
            type="primary",
            use_container_width=True,
        )
    with col2:
        gen_aud = st.button(
            "Generate Audio Recap",
            icon=":material/headphones:",
            use_container_width=True,
        )

    if gen_aud:
        try:
            with st.status("Generating 60-second audio briefing...", expanded=False) as status:
                st.session_state["audio_recap"] = _cached_audio_recap(doc_hash, formatted_text)
                status.update(label="Audio recap ready", state="complete")
        except Exception as err:
            st.error(f"Audio generation failed: {err}")

    if "audio_recap" in st.session_state:
        script, audio_bytes = st.session_state["audio_recap"]
        with st.container(border=True):
            st.markdown("##### :material/headphones: Audio Study Briefing")
            st.audio(audio_bytes, format="audio/mpeg")
            c_t, c_d = st.columns([3, 1])
            with c_t:
                with st.expander("View transcript"):
                    st.write(script)
            with c_d:
                st.download_button(
                    "Download MP3",
                    icon=":material/download:",
                    data=audio_bytes,
                    file_name="study_recap.mp3",
                    mime="audio/mpeg",
                    use_container_width=True,
                )

    if gen_sum or "summary" in st.session_state:
        if "summary" not in st.session_state:
            try:
                with st.status("Summarizing document & verifying citations...", expanded=False) as status:
                    st.session_state["summary"] = _cached_summary(doc_hash, formatted_text, pages)
                    status.update(label="Summary ready", state="complete")
            except Exception as err:
                st.error(f"Summary generation failed: {err}")
                return

        summary = st.session_state["summary"]
        st.markdown(
            f'<div class="sf-card"><div class="sf-card-title">{html.escape(summary.title)}</div><div class="sf-card-body">{html.escape(summary.tldr)}</div></div>',
            unsafe_allow_html=True,
        )

        st.download_button(
            "Export Summary (.md)",
            icon=":material/content_copy:",
            data=_summary_to_markdown(summary),
            file_name="study_summary.md",
            mime="text/markdown",
        )

        col_terms, col_sec = st.columns([1, 1.3], gap="large")
        with col_terms:
            st.markdown("##### Key Terms")
            for kt in summary.key_terms:
                quote_html = ""
                if verify_quote_in_page(kt.quote, kt.source_page, pages):
                    quote_html = f'<div class="sf-quote">"{html.escape(kt.quote)}"</div>'
                st.markdown(
                    f'<div class="sf-card"><div class="sf-card-title">{html.escape(kt.term)}<span class="sf-badge">Page {kt.source_page}</span></div><div class="sf-card-body">{html.escape(kt.definition)}</div>{quote_html}</div>',
                    unsafe_allow_html=True,
                )

        with col_sec:
            st.markdown("##### Section Takeaways")
            for sec in summary.sections:
                with st.expander(f"{sec.section_title} \u00b7 Page {sec.source_page}", expanded=True):
                    for bullet in sec.takeaways:
                        st.markdown(f"- {bullet}")
                    if verify_quote_in_page(sec.quote, sec.source_page, pages):
                        st.caption(f'Verified excerpt (Page {sec.source_page}): "{sec.quote}"')