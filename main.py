import asyncio
import logging
import os

from dotenv import load_dotenv
from telegram import ReplyKeyboardMarkup, ReplyKeyboardRemove, Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

from document_parser import extract_text_from_bytes
from pdf_generator import create_resume_pdf
from resume_analyzer import analyze_resume, generate_improved_resume, validate_content

load_dotenv()
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

WAIT_FOR_JD, WAIT_FOR_RESUME, WAIT_FOR_REFINED_CHOICE = range(3)

SUPPORTED = ("pdf", "docx", "htm", "html")
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB


def _ext_ok(filename: str) -> bool:
    return filename.lower().rsplit(".", 1)[-1] in SUPPORTED


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    first_name = update.effective_user.first_name or "there"
    logger.info("start command from user %s", update.effective_user.id)
    await update.message.reply_text(
        f"👋 Hi {first_name}, greetings!\n\n"
        "🤖 I am a *Resume Analyzer Bot*. How can I help you today?\n\n"
        "📋 Please upload the job description of the particular job (PDF, DOCX, HTM, or HTML).",
        parse_mode="Markdown",
        reply_markup=ReplyKeyboardRemove(),
    )
    context.user_data.clear()
    return WAIT_FOR_JD


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text(
        "Conversation cancelled. Type /start to begin again.",
        reply_markup=ReplyKeyboardRemove(),
    )
    context.user_data.clear()
    logger.info("Cancelled for user %s", update.effective_user.id)
    return ConversationHandler.END


async def handle_jd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message.document:
        await update.message.reply_text(
            "⚠️ Please upload the JD as a file (PDF, DOCX, HTM, or HTML)."
        )
        return WAIT_FOR_JD

    doc = update.message.document
    if doc.file_size > MAX_FILE_SIZE:
        await update.message.reply_text("⚠️ File is too large. Please upload a file smaller than 5MB.")
        return WAIT_FOR_JD

    filename = doc.file_name
    if not _ext_ok(filename):
        await update.message.reply_text(
            "❌ Unsupported format. Please upload the JD as PDF, DOCX, HTM, or HTML."
        )
        return WAIT_FOR_JD

    await update.message.reply_text("⏳ Reading Job Description...")
    file = await doc.get_file()
    raw = await file.download_as_bytearray()
    text = extract_text_from_bytes(raw, filename)

    if not text or text.strip() == "":
        await update.message.reply_text("❌ Couldn't read the file. Please try again with a valid document.")
        return WAIT_FOR_JD

    # Semantic Validation
    val = await asyncio.to_thread(validate_content, text, "Job Description")
    if val != "VALID":
        await update.message.reply_text(f"❌ *Validation Failed!*\n\n{val}\n\nPlease upload a proper Job Description.", parse_mode="Markdown")
        return WAIT_FOR_JD

    context.user_data["jd"] = text
    logger.info("JD received from %s", update.effective_user.id)

    await update.message.reply_text(
        "✅ Job description received!\n\n"
        "📄 *Step 2 of 2 — Upload Resume*\n"
        "Now please upload your resume (PDF only).",
        parse_mode="Markdown",
    )
    return WAIT_FOR_RESUME


async def handle_resume(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message.document:
        await update.message.reply_text("⚠️ Please upload your resume as a PDF file.")
        return WAIT_FOR_RESUME

    doc = update.message.document
    if doc.file_size > MAX_FILE_SIZE:
        await update.message.reply_text("⚠️ File is too large. Please upload a file smaller than 5MB.")
        return WAIT_FOR_RESUME

    filename = doc.file_name
    if not filename.lower().endswith(".pdf"):
        await update.message.reply_text("❌ Resume must be a PDF file. Please try again.")
        return WAIT_FOR_RESUME

    await update.message.reply_text("⏳ Analyzing your resume against the JD... please wait.")

    file = await doc.get_file()
    raw = await file.download_as_bytearray()
    text = extract_text_from_bytes(raw, filename)

    if not text or text.strip() == "":
        await update.message.reply_text("❌ Couldn't read the resume. Please upload a valid PDF.")
        return WAIT_FOR_RESUME

    # Semantic Validation
    val = await asyncio.to_thread(validate_content, text, "Resume/CV")
    if val != "VALID":
        await update.message.reply_text(f"❌ *Validation Failed!*\n\n{val}\n\nPlease upload a real Resume.", parse_mode="Markdown")
        return WAIT_FOR_RESUME

    context.user_data["resume"] = text
    jd = context.user_data.get("jd", "")

    try:
        result = await asyncio.to_thread(analyze_resume, jd, text)
    except Exception:
        logger.exception("Analysis error")
        await update.message.reply_text("❌ Something went wrong. Please try again.")
        context.user_data.clear()
        return ConversationHandler.END

    score = result.get("score", 0)
    summary = result.get("profile_summary", "")
    strengths = result.get("strengths", [])
    improvements = result.get("improvements", [])
    keywords = result.get("missing_keywords", [])

    # Special handling for scoring-time semantic failures (legacy check)
    if score < 0:
        reason = improvements[0] if improvements else "Validation failed."
        await update.message.reply_text(f"❌ *Validation Failed!*\n\n{reason}", parse_mode="Markdown")
        context.user_data.clear()
        return ConversationHandler.END

    # Score bar
    filled = round(score)
    bar = "🟩" * filled + "⬜" * (10 - filled)
    
    if score >= 8: grade = "🏆 Excellent"
    elif score >= 6: grade = "👍 Good"
    elif score >= 4: grade = "⚡ Average"
    else: grade = "🔴 Needs Work"

    message = f"✅ *Analysis Complete!*\n\n📊 *Score: {score}/10* — {grade}\n{bar}\n\n"
    if summary: message += f"👤 *Profile:* {summary}\n\n"
    if strengths: message += "💪 *Strengths:*\n" + "\n".join(f"  ✔ {s}" for s in strengths) + "\n\n"
    if improvements and score < 8:
        message += "🔧 *Improvements:*\n" + "\n".join(f"  • {i}" for i in improvements) + "\n\n"
    if keywords and score < 8:
        message += "🔑 *Missing Keywords:*\n  " + ", ".join(f"`{k}`" for k in keywords)

    await update.message.reply_text(message, parse_mode="Markdown")
    
    if score < 8:
        reply_markup = ReplyKeyboardMarkup([["Yes", "No"]], one_time_keyboard=True, resize_keyboard=True)
        await update.message.reply_text(
            "Would you like me to generate a highly-detailed, improved resume perfectly aligned with this JD?",
            reply_markup=reply_markup
        )
        return WAIT_FOR_REFINED_CHOICE
    else:
        await update.message.reply_text("Type /start to analyze another resume.", reply_markup=ReplyKeyboardRemove())
        context.user_data.clear()
        return ConversationHandler.END


async def handle_refined_choice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    choice = update.message.text.lower()
    if choice == "no":
        await update.message.reply_text("Okay! Type /start to begin again.", reply_markup=ReplyKeyboardRemove())
        context.user_data.clear()
        return ConversationHandler.END
        
    if choice != "yes":
        await update.message.reply_text("Reply 'Yes' or 'No'.")
        return WAIT_FOR_REFINED_CHOICE
        
    await update.message.reply_text("Generating your highly-detailed improved resume... ⏳", reply_markup=ReplyKeyboardRemove())
    
    jd = context.user_data.get("jd", "")
    resume = context.user_data.get("resume", "")
    
    try:
        refined_text = await asyncio.to_thread(generate_improved_resume, jd, resume)
        logger.info("Refined text generated, length: %d chars", len(refined_text or ""))
        pdf_bytes = await asyncio.to_thread(create_resume_pdf, refined_text, "Left")
        await update.message.reply_document(
            document=pdf_bytes,
            filename="Improved_Resume.pdf",
            caption="Here is your detailed, improved resume! 📄\n\nType /start for another.",
        )
    except Exception:
        logger.exception("PDF generation failed")
        await update.message.reply_text("❌ Error generating PDF. Try again later.")
        
    context.user_data.clear()
    return ConversationHandler.END


async def handle_invalid_jd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("⚠️ Please upload the JD as a file (PDF/DOCX), not text or a photo.")
    return WAIT_FOR_JD

async def handle_invalid_resume(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("⚠️ Please upload your Resume as a PDF file.")
    return WAIT_FOR_RESUME


def main() -> None:
    token = os.getenv("TELEGRAM_TOKEN")
    app = Application.builder().token(token).build()

    conv = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            WAIT_FOR_JD: [
                CommandHandler("start", start),
                CommandHandler("cancel", cancel),
                MessageHandler(filters.Document.ALL, handle_jd),
                MessageHandler(~filters.Document.ALL & ~filters.COMMAND, handle_invalid_jd)
            ],
            WAIT_FOR_RESUME: [
                CommandHandler("start", start),
                CommandHandler("cancel", cancel),
                MessageHandler(filters.Document.ALL, handle_resume),
                MessageHandler(~filters.Document.ALL & ~filters.COMMAND, handle_invalid_resume)
            ],
            WAIT_FOR_REFINED_CHOICE: [
                CommandHandler("start", start),
                CommandHandler("cancel", cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_refined_choice)
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        allow_reentry=True
    )

    app.add_handler(conv)
    app.run_polling()


if __name__ == "__main__":
    main()
