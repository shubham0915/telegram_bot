import io
import logging
from html.parser import HTMLParser

import PyPDF2
import docx

logger = logging.getLogger(__name__)


class _HTMLTextExtractor(HTMLParser):
    """Simple HTML parser that strips tags and collects text."""

    def __init__(self):
        super().__init__()
        self._parts = []
        self._skip = False

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip = True

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._skip = False

    def handle_data(self, data):
        if not self._skip:
            stripped = data.strip()
            if stripped:
                self._parts.append(stripped)

    def get_text(self):
        return "\n".join(self._parts)


def extract_text_from_bytes(file_bytes: bytes, filename: str) -> str:
    """Extract plain text from PDF, DOCX, HTM, or HTML files."""
    extracted_text = ""
    name = filename.lower()
    try:
        if name.endswith(".pdf"):
            reader = PyPDF2.PdfReader(io.BytesIO(file_bytes))
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    extracted_text += page_text + "\n"

        elif name.endswith(".docx"):
            document = docx.Document(io.BytesIO(file_bytes))
            for paragraph in document.paragraphs:
                extracted_text += paragraph.text + "\n"

        elif name.endswith(".htm") or name.endswith(".html"):
            parser = _HTMLTextExtractor()
            parser.feed(file_bytes.decode("utf-8", errors="ignore"))
            extracted_text = parser.get_text()

        else:
            extracted_text = "Unsupported file format."
            logger.warning("Unsupported document type: %s", filename)

    except Exception:
        extracted_text = "Failed to extract text from the uploaded file."
        logger.exception("Document parsing error for %s", filename)

    return extracted_text.strip()
