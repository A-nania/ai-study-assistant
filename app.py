import streamlit as st
from core.extractor import extract_text_from_file

st.set_page_config(page_title="AI Study Assistant", page_icon="📚", layout="wide")
st.title("📚 AI Study Assistant")

uploaded_file = st.file_uploader(
    "Upload your study material",
    type=["pdf", "docx", "txt"],
)

if uploaded_file is not None:
    file_bytes = uploaded_file.read()
    with st.spinner("Extracting text..."):
        pages = extract_text_from_file(uploaded_file.name, file_bytes)

    if not pages:
        st.error("No readable text found. If this is a scanned PDF, OCR will be needed.")
    else:
        st.success(f"Extracted {len(pages)} page(s) from **{uploaded_file.name}**")
        with st.expander("Preview extracted text"):
            for p in pages[:5]:  # Show first 5 pages
                st.markdown(f"**Page {p['page']}**")
                st.text(p["text"][:1000])