import json
import logging
import os

from dotenv import load_dotenv
from google import genai
from google.genai import types

logger = logging.getLogger(__name__)

load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))


SCORE_PROMPT_TEMPLATE = """
You are an expert ATS-friendly resume coach and recruiter. Compare the following Job Description with the provided Resume and produce strictly valid JSON.

Job Description:
{jd}

Resume:
{resume}

Instructions:
1. VALIDATION: 
   - If 'Job Description' does not resemble a job posting, set "score": -1 and explain why in "improvements".
   - If 'Resume' does not resemble a CV/Resume, set "score": -2 and explain why in "improvements".
2. If valid, score it 1-10.
3. Write a brief profile summary.
4. Highlight up to three strengths and three improvements.
5. Provide up to five missing keywords.

Return exactly this JSON:
{{
  "score": <integer>,
  "profile_summary": "<string>",
  "strengths": [<string>],
  "improvements": [<string>],
  "missing_keywords": [<string>]
}}
"""

VALIDATE_PROMPT_TEMPLATE = """
You are a professional document classifier. Determine if the following text is a {expected_type}.

Text snippet:
{text}

Instructions:
- If the text clearly belongs to a {expected_type}, return strictly the word "VALID".
- If it is random text, a different document type, or nonsense, return "INVALID: <brief reason>".
- Be professional and accurate.
"""

IMPROVE_PROMPT_TEMPLATE = """
You are a World-Class Executive Resume Writer. Rewrite the candidate's CV to perfectly align with the provided Job Description.

Job Description:
{jd}

Original CV/Resume:
{resume}

Instructions for a Premium, Comprehensive Rewrite:
- Provide a HIGHLY DETAILED, full-length, and professionally formatted resume.
- NO PLACEHOLDERS: Use the actual names, dates, contact info, and company names from the Original CV.
- STRUCTURE: 
  - NAME & CONTACT HEADER (Extract exactly from original)
  - PROFESSIONAL SUMMARY (A powerful paragraph summarizing experience and alignment with the JD)
  - CORE COMPETENCIES (Categorized list of skills, including JD keywords)
  - PROFESSIONAL EXPERIENCE (Company, Role, Dates, Location, followed by 4-6 detailed achievements)
  - PROJECTS (Project name, tech stack, and detailed impact)
  - EDUCATION (Degrees, Universities, Graduation Years)
- STYLE: Use strong action verbs. Quantify achievements. Maintain a high information density. 
- FORMATTING: Use only plain text. Use ALL CAPS for section headers. Use dashes (-) for bullet points.

Return ONLY the rewritten resume text. No intro, no closing.
"""


def validate_content(text: str, expected_type: str) -> str:
    """Pre-check if content is actually a Resume or JD."""
    # Use only first 3000 chars for validation to save tokens/time
    snippet = text[:3000]
    prompt = VALIDATE_PROMPT_TEMPLATE.format(text=snippet, expected_type=expected_type)
    
    logger.info("Validating content type: %s", expected_type)
    try:
        response = client.models.generate_content(
            model='gemini-flash-latest',
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.1)
        )
        res = response.text.strip().upper()
        if "VALID" in res and "INVALID" not in res:
            return "VALID"
        return response.text.strip()
    except Exception:
        logger.exception("Validation call failed")
        return "VALID" # Fallback to allow processing if AI is down


def analyze_resume(jd: str, resume: str) -> dict:
    """Step 1: Call the Gemini API to score the resume against the job description (JSON response)."""
    prompt = SCORE_PROMPT_TEMPLATE.format(jd=jd, resume=resume)

    logger.info("Analyzing resume vs JD with Gemini")
    try:
        response = client.models.generate_content(
            model='gemini-flash-latest',
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.2,
            ),
        )
        response_text = response.text.strip()
        
        # Strip markdown blocks
        if response_text.startswith("```json"):
            response_text = response_text[7:]
        elif response_text.startswith("```"):
            response_text = response_text[3:]
        if response_text.endswith("```"):
            response_text = response_text[:-3]
        response_text = response_text.strip()
        
        return json.loads(response_text)
    except Exception as e:
        logger.exception("Gemini scoring call failed")
        return {
            "score": 0,
            "profile_summary": "",
            "strengths": [],
            "improvements": [f"Analysis failed. Please try again. Error: {str(e)}"],
            "missing_keywords": []
        }

def generate_improved_resume(jd: str, resume: str) -> str:
    """Step 2: Generate a highly detailed, premium full-text improved resume."""
    prompt = IMPROVE_PROMPT_TEMPLATE.format(jd=jd, resume=resume)

    logger.info("Generating premium detailed resume with Gemini")
    try:
        response = client.models.generate_content(
            model='gemini-flash-latest',
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.3, # low temperature for professional consistency
            ),
        )
        return response.text.strip()
    except Exception:
        logger.exception("Gemini resume generation failed")
        return "Error generating improved resume. Please try again."
