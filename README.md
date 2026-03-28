# 🤖 Resume Analyzer Telegram Bot

An AI-powered Telegram bot that analyzes resumes against job descriptions, provides ATS-friendly scoring, and generates professionally revamped resumes in PDF format.

---

## 🚀 Overview

This bot streamlines the job application process by:
- **Scoring**: Evaluating how well a resume matches a specific Job Description (JD).
- **Insights**: Identifying strengths, improvements, and missing keywords.
- **Validation**: Using AI to ensure uploaded documents are actually Resumes or JDs.
- **Optimization**: Generating a high-impact, ATS-optimized version of the resume.
- **Delivery**: Exporting the revamped resume as a professional-grade PDF.

---

## 📊 Technical Workflow

The following diagram illustrates the conversation flow and backend logic:

```mermaid
graph TD
    A["User /start"] --> B["Bot: Request Job Description"]
    B --> C["User: Uploads JD (PDF/DOCX/HTML)"]
    C --> D{"Bot: Validates JD?"}
    D -- No --> B
    D -- Yes --> E["Bot: Request Resume"]
    E --> F["User: Uploads Resume (PDF)"]
    F --> G{"Bot: Validates Resume?"}
    G -- No --> E
    G -- Yes --> H["Bot: Analyze with Gemini API"]
    H --> I["Bot: Display Score & Feedback"]
    I --> J{"Score < 8?"}
    J -- No --> K["End / Restart"]
    J -- Yes --> L["Bot: Ask to Revamp Resume?"]
    L -- User: No --> K
    L -- User: Yes --> M["Bot: Generate Improved Resume text"]
    M --> N["Bot: Create PDF with fpdf2"]
    N --> O["Bot: Send PDF to User"]
    O --> K
```

---

## ☁️ AWS Deployment Architecture

This bot is highly available and designed to run seamlessly on an **AWS EC2 instance**. The architecture ensures secure, fast, and continuous operation:

```mermaid
graph LR
    User["👤 Telegram User"] <-->|Sends/Receives Documents| TS["💬 Telegram Servers"]
    
    subgraph AWS_Cloud ["☁️ AWS Cloud Environment"]
        subgraph EC2_Instance ["💻 EC2 Instance"]
            Bot["🤖 Python Bot App"]
            Parser["📄 Document Parser"]
        end
    end
    
    TS <-->|Long Polling API| Bot
    Bot <-->|Parses PDF/DOCX| Parser
    Bot <-->|LLM Queries| Gemini["🔮 Google Gemini API"]
```

### Flow Explanation
1. **User Interaction**: Users interact with the bot entirely through the Telegram App by sending commands and uploading files.
2. **Telegram Servers**: Telegram securely buffers these files and routes the interaction messages to the bot's endpoint.
3. **AWS EC2 Hosting**: The core Python application runs persistently (e.g., using `systemd` or `tmux`) on an AWS EC2 instance. This server polls the Telegram API for updates.
4. **Local Processing**: Once a document is fetched, it's processed locally on the EC2 instance using the PDF/HTML parsers to extract raw text.
5. **AI Integration**: The EC2 server securely transmits the extracted text to the **Google Gemini API** to generate similarity scores and write the revamped resume.
6. **PDF Delivery**: The improved PDF is generated instantly on the EC2 instance and securely streamed back to the user via Telegram.

---

## 🛠️ Tech Stack

- **Language**: Python 3.10+
- **Bot Framework**: `python-telegram-bot`
- **AI Engine**: **Google Gemini 1.5 Flash** (`google-genai`)
- **Parsing**: `PyPDF2` (PDF), `python-docx` (Word), `html.parser` (HTML)
- **PDF Generation**: `fpdf2`
- **Environment**: `python-dotenv`

---

## ⚙️ Setup & Installation

### 1. Prerequisites
- A Telegram Bot Token (from [@BotFather](https://t.me/botfather))
- A Google Gemini API Key (from [Google AI Studio](https://aistudio.google.com/))

### 2. Clone the Repository
```bash
git clone <your-repo-url>
cd resume_bot_project
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables
Create a `.env` file in the root directory:
```env
TELEGRAM_TOKEN=your_telegram_bot_token_here
GEMINI_API_KEY=your_gemini_api_key_here
```

### 5. Run the Bot
```bash
python main.py
```

---

## 📖 How to Use

1. **Start**: Send `/start` to the bot.
2. **Step 1**: Upload a Job Description file (PDF, DOCX, or HTML).
3. **Step 2**: Upload your Resume (PDF).
4. **Analysis**: The bot will provide a score out of 10, a profile summary, and specific tips.
5. **Improvement**: If your score is low, the bot will offer to rewrite your resume.
6. **Download**: If you accept, you'll receive an `Improved_Resume.pdf` ready for applications.

---

## 🔒 Safety & Validation
The bot includes a **Semantic Validation** layer using Gemini Flash to ensure that:
- The JD text actually resembles a job posting.
- The Resume text actually resembles a professional CV.
This prevents the bot from attempting to analyze random files or nonsense text.

---

## 🤝 Contributing
Contributions are welcome! Please feel free to submit a Pull Request.

---

## 📜 License
This project is licensed under the MIT License.
