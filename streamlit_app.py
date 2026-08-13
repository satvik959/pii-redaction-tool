import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import streamlit as st

from pii_redactor.documents.docx_processor import DocxRedactor


MAX_FILE_SIZE = 20 * 1024 * 1024


@st.cache_resource(show_spinner=False)
def load_redactor(remove_images: bool) -> DocxRedactor:
    return DocxRedactor(remove_images=remove_images)


def reset_result(file_id: str) -> None:
    if st.session_state.get("file_id") != file_id:
        st.session_state.file_id = file_id
        st.session_state.output = None
        st.session_state.summary = None


st.set_page_config(
    page_title="PII Redaction Tool",
    page_icon="🔒",
    layout="centered",
)

st.title("PII Redaction Tool")
st.write(
    "Upload a DOCX document to detect personally identifiable "
    "information and replace it with realistic pseudonyms."
)

st.info(
    "The tool detects names, email addresses, phone numbers, "
    "companies, physical addresses, SSNs, credit cards, dates of "
    "birth, IP addresses, URLs, PAN, Aadhaar and CIN."
)

uploaded_file = st.file_uploader(
    "Upload a DOCX document",
    type=["docx"],
    accept_multiple_files=False,
)

keep_images = st.checkbox(
    "Keep embedded images",
    value=False,
    help=(
        "Images are removed by default because they may contain "
        "photographs, signatures, QR codes or other PII."
    ),
)

if uploaded_file is not None:
    input_data = uploaded_file.getvalue()
    file_id = hashlib.sha256(input_data).hexdigest()
    reset_result(file_id)

    size_mb = len(input_data) / (1024 * 1024)

    st.write(f"Selected file: `{uploaded_file.name}`")
    st.write(f"File size: `{size_mb:.2f} MB`")

    if len(input_data) > MAX_FILE_SIZE:
        st.error("The uploaded file must be 20 MB or smaller.")
    elif not input_data.startswith(b"PK"):
        st.error("The uploaded file is not a valid DOCX package.")
    elif st.button(
        "Redact document",
        type="primary",
        use_container_width=True,
    ):
        try:
            with st.spinner(
                "Loading detection models and processing document..."
            ):
                with TemporaryDirectory() as temporary_directory:
                    workspace = Path(temporary_directory)
                    input_path = workspace / "input.docx"
                    output_path = workspace / "redacted_document.docx"

                    input_path.write_bytes(input_data)

                    redactor = load_redactor(
                        remove_images=not keep_images
                    )
                    summary = redactor.redact_file(
                        input_path,
                        output_path,
                    )

                    st.session_state.output = output_path.read_bytes()
                    st.session_state.summary = summary.as_dict()

            st.success("The document was redacted successfully.")
        except Exception as error:
            st.session_state.output = None
            st.session_state.summary = None
            st.error(f"Document processing failed: {error}")

if st.session_state.get("output") is not None:
    summary = st.session_state.summary

    st.subheader("Redaction summary")

    first_column, second_column, third_column = st.columns(3)

    first_column.metric(
        "Paragraphs scanned",
        summary["paragraphs_scanned"],
    )
    second_column.metric(
        "Paragraphs modified",
        summary["paragraphs_modified"],
    )
    third_column.metric(
        "Replacements",
        summary["replacements_made"],
    )

    replacements = summary.get("replacements_by_type", {})

    if replacements:
        st.write("Replacements by PII type")

        st.dataframe(
            [
                {
                    "PII type": entity_type,
                    "Replacements": count,
                }
                for entity_type, count in replacements.items()
            ],
            use_container_width=True,
            hide_index=True,
        )

    with st.expander("Complete processing summary"):
        public_summary = {
            key: value
            for key, value in summary.items()
            if key not in {"input_path", "output_path"}
        }
        st.json(public_summary)

    output_name = "redacted_document.docx"

    if uploaded_file is not None:
        output_name = f"redacted_{uploaded_file.name}"

    st.download_button(
        label="Download redacted DOCX",
        data=st.session_state.output,
        file_name=output_name,
        mime=(
            "application/vnd.openxmlformats-officedocument."
            "wordprocessingml.document"
        ),
        type="primary",
        use_container_width=True,
    )

    st.download_button(
        label="Download run summary",
        data=json.dumps(
            {
                key: value
                for key, value in summary.items()
                if key not in {"input_path", "output_path"}
            },
            indent=2,
            sort_keys=True,
        ),
        file_name="run_summary.json",
        mime="application/json",
        use_container_width=True,
    )

st.divider()
st.caption(
    "Uploaded documents are processed in temporary storage. "
    "Review the generated document before compliance-sensitive use."
)