
"""StudyLab Summary & Audio page with page-verified citations and MP3 recap."""

import html

import streamlit as st

from ai import generate_audio_recap, generate_summary, verify_quote_in_page
from core.errors import safe_user_message
from prompts import PROMPT_VERSION
from ui import render_page_header

# The cache is shared by every session on the server, so bound its size and
# age to keep memory use predictable. Entries are keyed by document content.
CACHE_MAX_ENTRIES = 32
CACHE_TTL_SECONDS = 6 * 60 * 60


@st.cache_data(
    show_spinner=False,
    max_entries=CACHE_MAX_ENTRIES,
    ttl=CACHE_TTL_SECONDS,
)
def _cached_summary(
    doc_hash: str,
    formatted_text: str,
    pages: list[dict],
    prompt_version: str = PROMPT_VERSION,
):
    # prompt_version is part of the cache key, so a prompt change is not
    # hidden behind a summary cached under the previous prompt.
    return generate_summary(formatted_text, pages=pages)


@st.cache_data(
    show_spinner=False,
    max_entries=CACHE_MAX_ENTRIES,
    ttl=CACHE_TTL_SECONDS,
)
def _cached_audio_recap(
    doc_hash: str,
    formatted_text: str,
    summary=None,
    timing_version: str = "audio-timing-v1",
):
    # Change this version when timing diagnostics need to bypass older cache entries.
    return generate_audio_recap(formatted_text, summary=summary)


def _summary_to_markdown(summary) -> str:
    """Formats the structured summary into a clean Markdown document."""

    lines = [
        f"# {summary.title}",
        "",
        summary.tldr,
        "",
        "## Key Terms",
    ]

    for term in summary.key_terms:
        lines.append(
            f"- **{term.term}** (Page {term.source_page}): {term.definition}"
        )

    lines.append("\n## Section Takeaways")

    for section in summary.sections:
        lines.append(
            f"\n### {section.section_title} (Page {section.source_page})"
        )

        for bullet in section.takeaways:
            lines.append(f"- {bullet}")

    return "\n".join(lines)


def _generate_summary_safely(
    doc_hash: str,
    formatted_text: str,
    pages: list[dict],
) -> None:
    """Generate a summary and replace the existing one only on success."""

    try:
        with st.status(
            "Summarizing document & verifying citations...",
            expanded=False,
        ) as status:
            new_summary = _cached_summary(
                doc_hash,
                formatted_text,
                pages,
            )

            status.update(label="Summary ready", state="complete")

        # Save only after successful generation.
        st.session_state["summary"] = new_summary

        st.session_state.pop("summary_generation_error", None)
        st.session_state.pop("summary_generation_request", None)

    except Exception as err:
        st.session_state["summary_generation_error"] = str(err)
        st.error(f"Summary generation failed: {safe_user_message(err)}")

        if "summary" in st.session_state:
            st.info("Your previously generated summary has been preserved.")


def _generate_audio_safely(
    doc_hash: str,
    formatted_text: str,
    summary=None,
) -> None:
    """Generate audio and preserve any previously successful recap."""

    try:
        with st.status(
            "Generating 60-second audio briefing...",
            expanded=False,
        ) as status:
            new_audio = _cached_audio_recap(
                doc_hash,
                formatted_text,
                summary,
                "audio-timing-v1",
            )

            status.update(label="Audio recap ready", state="complete")

        # Save only after successful generation.
        st.session_state["audio_recap"] = new_audio

        st.session_state.pop("audio_generation_error", None)
        st.session_state.pop("audio_generation_request", None)

    except Exception as err:
        st.session_state["audio_generation_error"] = str(err)
        st.error(f"Audio generation failed: {safe_user_message(err)}")

        if "audio_recap" in st.session_state:
            st.info("Your previously generated audio recap has been preserved.")


def render(doc_hash: str, formatted_text: str, pages: list[dict]):
    """Renders the Summary & Audio view."""

    render_page_header(
        "Summary & Audio",
        "Generate a page-cited study guide or listen to a 60-second audio recap.",
        doc_loaded=True,
    )

    st.markdown("#### Build your study guide")
    st.caption("Generate the written guide and audio recap independently. A successful result stays available if a later attempt fails.")

    col1, col2 = st.columns([1.2, 1], gap="medium")

    with col1:
        gen_sum = st.button(
            "Generate Study Summary"
            if "summary" not in st.session_state
            else "Regenerate Study Summary",
            icon=":material/auto_awesome:",
            type="primary",
            use_container_width=True,
        )

    with col2:
        gen_aud = st.button(
            "Generate Audio Recap"
            if "audio_recap" not in st.session_state
            else "Regenerate Audio Recap",
            icon=":material/headphones:",
            use_container_width=True,
        )

    if gen_sum:
        st.session_state["summary_generation_request"] = {
            "doc_hash": doc_hash,
        }

        _generate_summary_safely(
            doc_hash,
            formatted_text,
            pages,
        )

    if st.session_state.get("summary_generation_error"):
        if st.button(
            "Retry Summary Generation",
            icon=":material/refresh:",
            key="retry_summary_generation",
            use_container_width=True,
        ):
            request = st.session_state.get("summary_generation_request")

            if request and request.get("doc_hash") == doc_hash:
                _generate_summary_safely(
                    doc_hash,
                    formatted_text,
                    pages,
                )
            else:
                st.error(
                    "The previous summary request is unavailable. "
                    "Please generate the summary again."
                )

    if gen_aud:
        st.session_state["audio_generation_request"] = {
            "doc_hash": doc_hash,
        }

        _generate_audio_safely(
            doc_hash,
            formatted_text,
            st.session_state.get("summary"),
        )

    if st.session_state.get("audio_generation_error"):
        if st.button(
            "Retry Audio Generation",
            icon=":material/refresh:",
            key="retry_audio_generation",
            use_container_width=True,
        ):
            request = st.session_state.get("audio_generation_request")

            if request and request.get("doc_hash") == doc_hash:
                _generate_audio_safely(
                    doc_hash,
                    formatted_text,
                    st.session_state.get("summary"),
                )
            else:
                st.error(
                    "The previous audio request is unavailable. "
                    "Please generate the audio recap again."
                )

    # Display the most recently successful audio result.
    if "audio_recap" in st.session_state:
        script, audio_bytes = st.session_state["audio_recap"]

        with st.container():
            st.markdown("##### :material/headphones: Audio briefing")
            st.caption("Listen to the key ideas from your document.")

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

    # Always display an existing successful summary, even after a failed
    # regeneration attempt.
    if "summary" in st.session_state:
        summary = st.session_state["summary"]

        st.markdown("#### Study guide")
        st.markdown(
            f'<div class="sf-card sf-summary-overview">'
            f'<div class="sf-home-eyebrow">DOCUMENT SUMMARY</div>'
            f'<div class="sf-card-title">{html.escape(summary.title)}</div>'
            f'<div class="sf-card-body">{html.escape(summary.tldr)}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        removed = getattr(summary, "_removed_page_references", 0)
        if removed:
            st.caption(
                f"{removed} generated "
                f"{'entry was' if removed == 1 else 'entries were'} removed "
                "because they cited pages this document does not have."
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

            for term in summary.key_terms:
                quote_html = ""

                if verify_quote_in_page(
                    term.quote,
                    term.source_page,
                    pages,
                ):
                    quote_html = (
                        f'<div class="sf-quote">'
                        f'<span class="sf-verified-badge">'
                        f'✓ Verified · Page {term.source_page}</span><br>'
                        f'"{html.escape(term.quote)}"'
                        f'</div>'
                    )

                st.markdown(
                    f'<div class="sf-card">'
                    f'<div class="sf-card-title">'
                    f'{html.escape(term.term)}'
                    f'<span class="sf-badge">Page {term.source_page}</span>'
                    f'</div>'
                    f'<div class="sf-card-body">'
                    f'{html.escape(term.definition)}'
                    f'</div>'
                    f'{quote_html}'
                    f'</div>',
                    unsafe_allow_html=True,
                )

        with col_sec:
            st.markdown("##### Section Takeaways")

            for section in summary.sections:
                with st.expander(
                    f"{section.section_title} · Page {section.source_page}",
                    expanded=False,
                ):
                    for bullet in section.takeaways:
                        st.markdown(f"- {bullet}")

                    if verify_quote_in_page(
                        section.quote,
                        section.source_page,
                        pages,
                    ):
                        st.markdown(
                            f'<div class="sf-quote">'
                            f'<span class="sf-verified-badge">'
                            f'✓ Verified · Page {section.source_page}</span><br>'
                            f'"{html.escape(section.quote)}"'
                            f'</div>',
                            unsafe_allow_html=True,
                        )
