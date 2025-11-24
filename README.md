SDE INTERVIEW PRACTICE AGENT — README

The SDE Interview Practice Agent is an interactive Streamlit application designed to simulate a real FAANG-style software engineering interview. It automatically asks structured interview questions, evaluates your answers, provides quick scoring for communication, technical, and behavioral skills, and finally produces a full evaluation report with charts and downloadable results. The UI has a modern neon-themed chat interface, providing an immersive interview experience.

SETUP INSTRUCTIONS

Download or clone the repository.

Create a virtual environment:
python -m venv venv
venv\Scripts\activate (Windows)
source venv/bin/activate (Mac/Linux)

Install dependencies:
pip install -r requirements.txt

Create a .env file in the project root and add:
GROQ_API_KEY=your_api_key_here

Run the application:
streamlit run app.py

The application will open in your browser with the interactive interview interface.

PROJECT ARCHITECTURE

The core architecture of the SDE Interview Agent consists of the following components:

Streamlit Frontend
The UI is built with Streamlit, enhanced using custom CSS for a neon futuristic theme. Messages from the user and the bot are rendered in a chat-style format with styled HTML blocks.

State Management
The application uses Streamlit’s session_state to persist central data throughout the interview, such as:

Chat messages

Question index

User answers

Quick scoring results

Final evaluation text

Aggregated metrics for visualizations

Question Engine
A predefined list of SDE interview questions is used. The bot advances strictly one question at a time, following a deterministic progression until the final question is reached.

Scoring Logic
The system evaluates user input with a heuristic model:

Communication score based on text length

Technical score based on presence of known tech keywords

Behavioral score based on verbs like led, managed, coordinated

A nonsense detector to catch invalid responses

These scores are displayed after each answer.

LLM Evaluation Using Groq
The Groq LLM (LLaMA-based) is used only once — to produce the final structured evaluation after all questions are answered. This makes the system fast and predictable.

Audio Output (TTS)
The bot’s responses are spoken aloud using gTTS and embedded as an autoplay audio element.

Charts and Visual Report
Matplotlib is used to render:

A bar chart showing quick scores

A radar chart showing communication, technical, behavioral, problem solving, and collaboration metrics

The final evaluation and scores are displayed in a neon-themed dashboard.
A final markdown report is generated and available for download.

DESIGN DECISIONS

One Question at a Time
Mimics an actual interviewer’s workflow and prevents overwhelming the user.

No Praise or Summary
The interviewer remains professional and neutral, without summarizing or rating answers conversationally.

Heuristic Feedback
Quick scores provide direction without relying on an LLM for everything.

LLM Usage Only for Final Evaluation
Ensures speed, predictability, and cost-efficiency.

Typed Input Only
Voice input was intentionally removed to keep the system simple and reliable.

Clean and Modern UI
The neon theme enhances user engagement and simulates the feel of a premium AI assistant interview experience.

PROJECT STRUCTURE

Your project should look like this:

app.py
requirements.txt
.env
README.md
assets (optional for logos, images, and styling)

FUTURE IMPROVEMENTS

Here are possible enhancements you can add:

Add more question sets (system design, DSA, senior-level behavioral)

Introduce difficulty levels (SDE I, SDE II, Senior)

Support PDF export using reportlab

Add resume parser integration

Add interview playback or answer review

Add analytics for tracking improvement over time
