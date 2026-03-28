import logging
import re
from fpdf import FPDF

logger = logging.getLogger(__name__)

def sanitize_text(text: str) -> str:
    # Replace tabs with spaces
    text = text.replace("\t", "    ")
    # Replace common unicode characters from LLMs with ascii equivalents
    text = text.replace("•", "-").replace("–", "-").replace("—", "-")
    text = text.replace("‘", "'").replace("’", "'").replace("“", '"').replace("”", '"')
    text = text.replace("…", "...")
    # remove any remain asterisk that LLM might put for bolding
    text = text.replace("*", "")
    
    # Break any unbroken sequence of characters longer than 60 chars to prevent FPDF crash
    text = re.sub(r"([^\s]{60})", r"\1 ", text)
    
    # encode to latin-1 and ignore bad characters, then decode back so fpdf works
    # This is critical for FPDF's default fonts.
    return text.encode("latin-1", "ignore").decode("latin-1")

def create_resume_pdf(content: str, alignment: str) -> bytes:
    """Build a simple PDF from the refined resume text."""
    pdf = FPDF()
    pdf.set_title("Improved Resume")
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.set_font("Helvetica", size=10) # slightly smaller font for higher density

    align_map = {"Left": "L", "Center": "C", "Right": "R"}
    align = align_map.get(alignment, "L")

    lines = content.splitlines()
    logger.info("Generating PDF with %d lines, content length %d", len(lines), len(content))
    
    # Effective width calculation
    # Page width - both margins
    effective_width = pdf.w - 2 * pdf.l_margin
    
    for line in lines:
        cleaned = line.strip()
        if not cleaned:
            pdf.ln(4) # slightly smaller line spacing for density
            continue
            
        cleaned = sanitize_text(cleaned)
        if not cleaned.strip():
            continue
            
        try:
            # Explicitly reset X to the left margin for every line
            pdf.set_x(pdf.l_margin)
            # Use effective_width explicitly instead of 0
            pdf.multi_cell(w=effective_width, h=6, txt=cleaned, align=align)
        except Exception as e:
            logger.warning("Skipping unrenderable PDF chunk (length %d): %s", len(cleaned), str(e))

    # FPDF2 output() returns bytearray
    output = pdf.output()
    logger.info("PDF generated successfully, size %d bytes", len(output))
    return bytes(output)
