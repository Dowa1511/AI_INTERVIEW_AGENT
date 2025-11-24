
# app.py
import streamlit as st
import os
from dotenv import load_dotenv
from groq import Groq
import re
import random
import io
import textwrap
from datetime import datetime
import matplotlib.pyplot as plt
import numpy as np
from gtts import gTTS
from pydub import AudioSegment
import base64
from audiorecorder import audiorecorder
import base64
from pydub import AudioSegment

def tts_audio_base64(text):
    tts = gTTS(text)
    tts.save("temp_audio.mp3")

    with open("temp_audio.mp3", "rb") as f:
        audio_bytes = f.read()

    audio_b64 = base64.b64encode(audio_bytes).decode()
    audio_html = f"""
        <audio autoplay>
            <source src="data:audio/mp3;base64,{audio_b64}" type="audio/mp3">
        </audio>
    """
    return audio_html

def clean_evaluation_text(text):
    """Remove duplicated headings like 'Strengths s:' or 'Areas for improvement s:'."""
    if not text:
        return text

    # Normalize spacing
    t = text

    # Remove broken duplicated heading blocks
    t = re.sub(r"Strengths\s*s:?[\s\S]*?Areas for Improvement", "Strengths:\n", t, flags=re.IGNORECASE)
    t = re.sub(r"Areas for improvement\s*s:?", "Areas for Improvement:", t, flags=re.IGNORECASE)

    # Remove ANY isolated "s:" or "s for improvement:"
    t = re.sub(r"\bs:?[\s]*$", "", t, flags=re.MULTILINE | re.IGNORECASE)
    t = re.sub(r"s for improvement:?", "", t, flags=re.IGNORECASE)

    # Remove duplicate headings one by one
    t = re.sub(r"Strengths\s*Strengths", "Strengths", t, flags=re.IGNORECASE)
    t = re.sub(r"Areas for Improvement\s*Areas for Improvement", "Areas for Improvement", t, flags=re.IGNORECASE)

    # Remove bullet-less leftover blank blocks
    t = re.sub(r"Strengths\s*:\s*$", "Strengths:\n- (none provided)", t, flags=re.IGNORECASE)
    t = re.sub(r"Areas for Improvement\s*:\s*$", "Areas for Improvement:\n- (none provided)", t, flags=re.IGNORECASE)

    return t.strip()
def strip_trailing_garbage(text):
    """
    Removes ONLY the accidental leftover trailing Strengths/Areas blocks
    that appear AFTER the real evaluation.
    Does not touch dashboard content or valid text.
    """
    # Remove any repeated block beginning with "Strengths" or "Areas"
    pattern = r"(Strengths\s*\n[\s\S]+?)(?=Final Recommendation:)"
    text = re.sub(pattern, "", text, flags=re.IGNORECASE)

    # Remove any garbage AFTER the Final Recommendation line
    pattern2 = r"(Final Recommendation:\s*(Hire|No Hire|On Hold).*)"
    match = re.search(pattern2, text, flags=re.IGNORECASE | re.DOTALL)
    if match:
        return match.group(1).strip()

    return text.strip()



# -----------------------------
# Configuration / asset path
# -----------------------------
# Use the uploaded file path (developer-provided) as file:// URL
LOGO_FILE_URL = "file:///mnt/data/2418c4b5-8f71-4d37-ace0-814cb2675762.png"

# -----------------------------
# Helpers: nonsense detection & scoring
# -----------------------------
def is_nonsense(text: str) -> bool:
    """Semi-strict nonsense detector (Mode C)."""
    if not text:
        return True
    t = text.strip().lower()

    # common short words allowed
    common_short_words = {"hi", "hey", "ok", "yes", "no", "yo", "api", "jwt", "sql", "ml", "ai"}
    if len(t) <= 2 and t not in common_short_words:
        return True

    # pure consonant runs (>=4 consonants)
    if re.fullmatch(r"[bcdfghjklmnpqrstvwxyz]{4,}", t):
        return True

    # keyboard smash patterns
    smash_patterns = ["asdf", "dfgh", "qwer", "zxcv", "vbnm", "tyui", "hjkl"]
    if any(p in t for p in smash_patterns):
        return True

    # too many non-letter chars
    non_letters = sum(1 for c in t if not c.isalpha() and c not in " .,-_/")
    if non_letters / max(1, len(t)) > 0.6:
        return True

    # repeated small set of chars
    if len(set(t)) <= 3 and len(t) > 6:
        return True

    # suspicious interleaving letters+digits "k3j4" etc.
    if re.search(r"[a-zA-Z]+\d+\w*|\d+[a-zA-Z]+\w*", t):
        return True

    return False


def quick_score_answer(text: str) -> dict:
    """Light heuristic scoring for feedback."""
    if not text:
        return {"communication": 0, "technical": 0, "behavioral": 0}
    t = text.strip()
    words = len(re.findall(r"\w+", t))
    comm = min(10, max(0, int(words * 1.1)))
    tech_keywords = [
        "api", "database", "cache", "sql", "nosql", "aws", "gcp", "azure", "docker", "kubernetes",
        "node", "python", "java", "c++", "golang", "algorithm", "complexity", "auth", "jwt",
        "rest", "graphql", "redis", "postgres", "mongodb", "react", "backend", "frontend", "server"
    ]
    tech_hits = sum(1 for k in tech_keywords if k in t.lower())
    technical = min(10, tech_hits * 3)
    beh_keywords = [" i ", "we ", "led", "managed", "coordinat", "learn", "deliver", "priorit"]
    beh_hits = sum(1 for k in beh_keywords if k in (" " + t.lower() + " "))
    behavioral = min(10, beh_hits * 3)
    if is_nonsense(t):
        return {"communication": 0, "technical": 0, "behavioral": 0}
    return {"communication": comm, "technical": technical, "behavioral": behavioral}


def generate_acknowledgement(user_text: str) -> str:
    """
    A2-Soft: one short phrase + one natural phrase,
    slightly context-aware but never summarizing or praising.
    """
    t = (user_text or "").strip().lower()
    short_phrases = ["Alright.", "Okay.", "Got it.", "Understood.", "Sure."]
    natural_phrases = [
        "Let's move to the next question —",
        "Okay. Let's continue —",
        "Alright, let's go on —",
        "Good. Next question —",
        "Okay. Moving on —"
    ]

    project_indicators = ["website", "app", "project", "service", "feature", "system", "prototype"]
    tech_indicators = ["python", "node", "react", "docker", "kubernetes", "api", "database", "sql"]

    if any(p in t for p in project_indicators):
        natural_phrases = ["Okay. Let's move to the next question —", "Alright, let's continue —"]
    elif any(k in t for k in tech_indicators):
        natural_phrases = ["Alright. Let's move on to the next question —", "Okay. Next question —"]

    short = random.choice(short_phrases)
    natural = random.choice(natural_phrases)
    return short + " " + natural


# -----------------------------
# System prompt (for evaluation)
# -----------------------------
SYSTEM_PROMPT = """
You are a senior Software Development Engineer interviewer.

Tone:
- Direct, professional, and slightly conversational.
- Short, clear, and neutral — do NOT praise, do NOT add opinions.

Rules:
- Ask one question at a time.
- Do NOT summarize the candidate's answer.
- If candidate answer is unclear, prompt to rephrase and do NOT advance.
- Follow the given question list exactly for the interview.
"""

# -----------------------------
# Load API key (Groq) and page config
# -----------------------------
load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

st.set_page_config(page_title="SDE Interview Agent", page_icon="🤖", layout="centered")

# -----------------------------
# Questions list
# -----------------------------
SDE_QUESTIONS = [
    "Tell me about yourself.",
    "Tell me about one of your recent projects.",
    "What was your role in that project?",
    "What challenges did you face during that project?",
    "How did you solve those challenges?",
    "If you rebuilt that project now, what would you improve?",
    "What’s the difference between an array and a linked list?",
    "What is the time complexity of common operations on arrays vs linked lists?",
    "How would you find the first non-repeating character in a string?",
    "How would you design a URL shortener like bit.ly?",
    "Tell me about a time your team faced a conflict or setback.",
    "How did you handle that situation, and what did you learn?",
    "Final question: Why should we hire you as an SDE?"
]

# -----------------------------
# UI: Neon / Futuristic CSS
# -----------------------------
css = """
<style>
:root{
  --bg-1: #05060a;
  --bg-2: #071227;
  --muted: #9fb0c6;
  --neon-1: #7b61ff;
  --neon-2: #39e0c0;
}
[data-testid="stAppViewContainer"] > .main {
  background:
    radial-gradient(600px 300px at 8% 12%, rgba(123,97,255,0.06), transparent 8%),
    radial-gradient(500px 300px at 92% 88%, rgba(57,224,192,0.04), transparent 8%),
    linear-gradient(180deg, var(--bg-1), var(--bg-2));
  color: #dfe9f5;
  min-height:100vh;
}
.block-container { max-width: 1000px; padding-top: 18px; padding-bottom: 30px; }
.panel { border-radius: 14px; padding: 18px; background: linear-gradient(180deg, rgba(255,255,255,0.02), rgba(255,255,255,0.01)); border:1px solid rgba(255,255,255,0.03); box-shadow: 0 12px 40px rgba(2,6,23,0.7); }
.header { display:flex; align-items:center; gap:14px; margin-bottom:12px; }
.logo { width:56px; height:56px; border-radius:12px; display:flex; align-items:center; justify-content:center; font-size:32px; background: linear-gradient(135deg, rgba(123,97,255,0.15), rgba(57,224,192,0.06)); border:1px solid rgba(255,255,255,0.03); }
.title-block { display:flex; flex-direction:column; }
.title { font-size:26px; font-weight:700; color: #e6eefc; }
.subtitle { color: var(--muted); font-size:13px; margin-top:2px; }
.instruction { margin-top:8px; margin-bottom:12px; padding:10px 12px; border-radius:10px; background: linear-gradient(90deg, rgba(123,97,255,0.02), rgba(57,224,192,0.01)); border:1px solid rgba(255,255,255,0.02); color:var(--muted); font-size:13px; }
.chat-area { display:flex; flex-direction:column; gap:12px; max-height:540px; overflow-y:auto; padding:8px; border-radius:8px; }
.msg-row { display:flex; gap:12px; align-items:flex-start; }
.msg-row.right { justify-content:flex-end; }
.bubble-wrap { max-width:78% !important; display:flex; flex-direction:column; }
.avatar { width:42px; height:42px; border-radius:10px; display:flex; align-items:center; justify-content:center; font-size:18px; }
.avatar.bot { background: linear-gradient(135deg, #7b61ff, #39e0c0); color:white; box-shadow: 0 8px 30px rgba(123,97,255,0.06); }
.avatar.user { background: rgba(255,255,255,0.04); color:white; }
.msg { padding:12px 16px; border-radius:12px; font-size:15px; line-height:1.45; }
.msg.bot { background: linear-gradient(180deg, rgba(255,255,255,0.03), rgba(255,255,255,0.01)); border-left:4px solid rgba(123,97,255,0.9); color:#eaf4ff; }
.msg.user { background: rgba(255,255,255,0.04); border-right:4px solid rgba(123,97,255,0.16); color:#f7fbff; text-align:left; }
.input-hint { margin-top:14px; text-align:center; color:var(--muted); font-size:13px; padding-bottom:4px; }
.quick-feedback { font-size:12px; color:#9fb0c6; margin-top:6px; margin-bottom:6px; }

/* Dashboard neon tweaks */
.neon-card { background: linear-gradient(180deg, rgba(255,255,255,0.02), rgba(255,255,255,0.01)); border-radius:12px; padding:12px; border:1px solid rgba(123,97,255,0.12); box-shadow: 0 10px 40px rgba(59,190,210,0.03); color:#eaf4ff; }
.row { display:flex; gap:12px; }
.col { flex:1; }
.kpi { font-size:18px; font-weight:700; color:#ffffff; }
.kpi-sub { font-size:12px; color:var(--muted); }
</style>
"""
st.markdown(css, unsafe_allow_html=True)

# -----------------------------
# Panel + header
# -----------------------------
st.markdown('<div class="panel">', unsafe_allow_html=True)

# Use emoji as logo in header block for consistent appearance
header_html = (
    '<div class="header">'
    '<div class="logo">🤖</div>'
    '<div class="title-block">'
    '<div class="title">SDE Interview Practice Agent</div>'
    '<div class="subtitle">FAANG-style mock interviewer — concise and conversational.</div>'
    '</div>'
    '</div>'
)
st.markdown(header_html, unsafe_allow_html=True)

st.markdown('<div class="instruction">Quick start: Answer naturally. Press Enter to submit. After the final question, the system will generate a concise evaluation and a neon-style dashboard.</div>', unsafe_allow_html=True)
st.markdown('<div class="chat-area">', unsafe_allow_html=True)

# -----------------------------
# Session state initialization
# -----------------------------
if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": "Hi! I'm your SDE interviewer. Let's get started — tell me about yourself."}
    ]
    st.session_state.question_index = 0
if "answers" not in st.session_state:
    st.session_state.answers = []
if "scores" not in st.session_state:
    st.session_state.scores = []
if "progress" not in st.session_state:
    st.session_state.progress = 0
if "evaluation_text" not in st.session_state:
    st.session_state.evaluation_text = None


for m in st.session_state.messages:
    role = m["role"]
    content = m["content"].replace("\n", "<br/>")
    if role == "assistant":
        html = (
            '<div class="msg-row">'
            '<div class="avatar bot">🤖</div>'
            '<div class="bubble-wrap"><div class="msg bot">' + content + '</div></div>'
            '</div>'
        )
    else:
        html = (
            '<div class="msg-row right">'
            '<div class="bubble-wrap"><div class="msg user">' + content + '</div></div>'
            '<div class="avatar user">👤</div>'
            '</div>'
        )
    st.markdown(html, unsafe_allow_html=True)

st.markdown('</div>', unsafe_allow_html=True)  # close chat-area
st.markdown('<div class="input-hint">Type your answer and press Enter.</div>', unsafe_allow_html=True)


user_input = st.chat_input("Your answer...")




if user_input:
    # Nonsense detection (semi-strict)
    if is_nonsense(user_input):
        bot_reply = "I didn't quite follow that — could you rephrase it?"
        st.session_state.messages.append({"role": "assistant", "content": bot_reply})
        st.markdown(
            '<div class="msg-row">'
            '<div class="avatar bot">🤖</div>'
            '<div class="bubble-wrap"><div class="msg bot">' + bot_reply + '</div></div>'
            '</div>',
            unsafe_allow_html=True
        )
        st.rerun()

    # store user answer & quick score
    st.session_state.messages.append({"role": "user", "content": user_input})
    st.session_state.answers.append(user_input)
    score = quick_score_answer(user_input)
    st.session_state.scores.append(score)
    st.session_state.progress += 1

    # render user message
    user_html = (
        '<div class="msg-row right">'
        '<div class="bubble-wrap"><div class="msg user">' + user_input.replace("\n", "<br/>") + '</div></div>'
        '<div class="avatar user">👤</div>'
        '</div>'
    )
    st.markdown(user_html, unsafe_allow_html=True)

    # quick feedback
    feedback_html = (
        '<div class="quick-feedback">Quick feedback — Communication: {comm} / 10 | Technical: {tech} / 10 | Behavioral: {beh} / 10</div>'
    ).format(comm=score["communication"], tech=score["technical"], beh=score["behavioral"])
    st.markdown(feedback_html, unsafe_allow_html=True)

    # next question or final evaluation
    if st.session_state.question_index < len(SDE_QUESTIONS) - 1:
        st.session_state.question_index += 1
        next_q = SDE_QUESTIONS[st.session_state.question_index]

        # difficulty scaling
        last_tech = st.session_state.scores[-1]["technical"] if st.session_state.scores else 0
        if last_tech >= 6:
            if "design" in next_q.lower() or "url shortener" in next_q.lower():
                next_q = next_q + " (Focus on data model and key generation.)"
            else:
                next_q = next_q + " (Provide detailed technical reasoning.)"

        # A2-Soft ack + next question
        ack = generate_acknowledgement(user_input)
        bot_reply = ack + "\n\n" + next_q

    else:
        closing = "Alright. That concludes the interview — I’ll prepare your evaluation now."
        st.session_state.messages.append({"role": "assistant", "content": closing})
        st.markdown(
            '<div class="msg-row">'
            '<div class="avatar bot">🤖</div>'
            '<div class="bubble-wrap"><div class="msg bot">' + closing + '</div></div>'
            '</div>',
            unsafe_allow_html=True
        )

        # prepare evaluation prompt
        answers_text = ""
        for i, (ans, sc) in enumerate(zip(st.session_state.answers, st.session_state.scores)):
            q_text = SDE_QUESTIONS[i] if i < len(SDE_QUESTIONS) else f"Q{i+1}"
            answers_text += "Q{}: {}\nA: {}\nScore: {}\n\n".format(i + 1, q_text, ans, sc)

        aggregate_scores = {
            "communication": sum(s["communication"] for s in st.session_state.scores) / max(1, len(st.session_state.scores)),
            "technical": sum(s["technical"] for s in st.session_state.scores) / max(1, len(st.session_state.scores)),
            "behavioral": sum(s["behavioral"] for s in st.session_state.scores) / max(1, len(st.session_state.scores)),
        }
        evaluation_prompt = f"""
        You are a senior SDE interviewer. Provide a structured final evaluation.

        Your response MUST follow this format exactly:

        Communication: <score 1–10>
        Technical Knowledge: <score 1–10>
        Problem Solving: <score 1–10>
        Behavioral Skills: <score 1–10>

        Strengths:
        - <bullet 1>
        - <bullet 2>
        - <bullet 3>

        Areas for Improvement:
        - <bullet 1>
        - <bullet 2>
        - <bullet 3>

        Final Recommendation: <Hire / No Hire / On Hold>

        Candidate Answers:
        {answers_text}

        (Quick aggregated metrics for reference — do NOT repeat them directly:
        Communication={aggregate_scores["communication"]:.1f},
        Technical={aggregate_scores["technical"]:.1f},
        Behavioral={aggregate_scores["behavioral"]:.1f})
        """


        try:
            response = client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": evaluation_prompt}
                ]
            )
            raw_eval = response.choices[0].message.content
            bot_reply = raw_eval.strip()




        except Exception:
            bot_reply = "Evaluation unavailable right now; please try again later."


    # store & render assistant reply
    st.session_state.messages.append({"role": "assistant", "content": bot_reply})
    bot_html = (
        '<div class="msg-row">'
        '<div class="avatar bot">🤖</div>'
        '<div class="bubble-wrap"><div class="msg bot">' + bot_reply.replace("\n", "<br/>") + '</div></div>'
        '</div>'
    )
    st.markdown(bot_html, unsafe_allow_html=True)
    audio_html = tts_audio_base64(bot_reply)
    st.markdown(audio_html, unsafe_allow_html=True)


    # If this reply looks like a final evaluation, store it for dashboard
    # Heuristic: evaluation contains lines like "Communication:" or "Final Recommendation"
    if ("Communication" in bot_reply and "Final Recommendation" in bot_reply) or "Evaluation unavailable" in bot_reply:
        st.session_state.evaluation_text = bot_reply
        # compute final aggregated numeric scores for charts (use the quick aggregate as baseline)
        st.session_state.aggregated_scores = aggregate_scores

# -----------------------------
# Dashboard (neon style) — show only after evaluation exists
# -----------------------------
def draw_bar_chart(scores):
    labels = ["Communication", "Technical", "Behavioral"]
    values = [scores["communication"], scores["technical"], scores["behavioral"]]
    fig, ax = plt.subplots(figsize=(6, 3.2))
    x = np.arange(len(labels))
    bars = ax.bar(x, values)
    ax.set_ylim(0, 10)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=11)
    ax.set_yticks(range(0, 11, 1))
    ax.set_ylabel("Score (0-10)")
    # subtle neon edges (no explicit colors required; matplotlib defaults allowed)
    for bar in bars:
        bar.set_edgecolor('#7b61ff')
        bar.set_linewidth(1.8)
    fig.tight_layout()
    return fig

def draw_radar(scores):
    # Radar chart for strengths: use 5 axes: Comm, Tech, Behavioral, Problem Solving (derive), Collaboration (derive)
    comm = scores["communication"]
    tech = scores["technical"]
    beh = scores["behavioral"]
    # derive simple heuristics for problem solving & collaboration
    prob = min(10, (tech + comm) / 2)
    coll = min(10, (beh + comm) / 2)
    categories = ["Communication", "Technical", "Behavioral", "Problem Solving", "Collaboration"]
    values = [comm, tech, beh, prob, coll]
    # radar setup
    N = len(categories)
    angles = np.linspace(0, 2 * np.pi, N, endpoint=False).tolist()
    values += values[:1]
    angles += angles[:1]
    fig = plt.figure(figsize=(4.0, 4.0))
    ax = fig.add_subplot(111, polar=True)
    ax.plot(angles, values, linewidth=2)
    ax.fill(angles, values, alpha=0.25)
    ax.set_thetagrids(np.degrees(angles[:-1]), categories)
    ax.set_ylim(0, 10)
    return fig

def build_markdown_report(evaluation_text, agg_scores, answers):
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    md = f"# Interview Report — {now}\n\n"
    md += "## Aggregated Quick Scores\n\n"
    md += f"- Communication: {agg_scores['communication']:.1f}/10\n"
    md += f"- Technical: {agg_scores['technical']:.1f}/10\n"
    md += f"- Behavioral: {agg_scores['behavioral']:.1f}/10\n\n"
    md += "## Candidate Answers\n\n"
    for i, a in enumerate(answers, start=1):
        q = SDE_QUESTIONS[i-1] if i-1 < len(SDE_QUESTIONS) else f"Q{i}"
        md += f"**Q{i}. {q}**\n\n{a}\n\n"
    md += "## Evaluator Comments\n\n"
    md += evaluation_text + "\n\n"
    return md

if st.session_state.evaluation_text:
    st.markdown('<hr style="border:1px solid rgba(123,97,255,0.12);"/>', unsafe_allow_html=True)
    st.markdown('<div style="margin-top:12px"></div>', unsafe_allow_html=True)
    st.markdown('<div class="row">', unsafe_allow_html=True)
    # left column: charts and KPIs
    with st.container():
        st.markdown('<div class="col">', unsafe_allow_html=True)
        st.markdown('<div class="neon-card">', unsafe_allow_html=True)
        st.markdown('<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">'
                    '<div style="font-weight:700">Interview Summary</div>'
                    '<div style="color:#9fb0c6;font-size:12px;">Generated report</div>'
                    '</div>', unsafe_allow_html=True)
        agg = st.session_state.aggregated_scores
        # charts
        fig_bar = draw_bar_chart(agg)
        st.pyplot(fig_bar)
        fig_radar = draw_radar(agg)
        st.pyplot(fig_radar)
        st.markdown('</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

    # right column: cards with strengths, weaknesses and download
    st.markdown('<div style="width:18px"></div>', unsafe_allow_html=True)
    st.markdown('<div style="flex:0.9">', unsafe_allow_html=True)
    st.markdown('<div class="neon-card">', unsafe_allow_html=True)
    st.markdown('<div style="font-weight:700;margin-bottom:6px">Detailed Evaluation</div>', unsafe_allow_html=True)
    st.markdown('<pre style="white-space:pre-wrap;background:transparent;border:none;padding:0;margin:0;color:#dfe9f5;">' + st.session_state.evaluation_text.replace("\n","<br/>") + '</pre>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

    # Downloadable markdown report
    md = build_markdown_report(st.session_state.evaluation_text, st.session_state.aggregated_scores, st.session_state.answers)
    b = io.BytesIO(md.encode("utf-8"))
    st.markdown('<div style="height:14px"></div>', unsafe_allow_html=True)
    st.download_button(label="📥 Download report (Markdown)", data=b, file_name="interview_report.md", mime="text/markdown")

    st.markdown('</div>', unsafe_allow_html=True)  # close right column area
    st.markdown('</div>', unsafe_allow_html=True)  # close row

# -----------------------------
# Footer + close panel
# -----------------------------
st.markdown("<div style='text-align:center;color:#9fb0c6;font-size:12px;margin-top:12px;'>Press Enter to submit • Neon dashboard enabled</div>", unsafe_allow_html=True)
st.markdown('</div>', unsafe_allow_html=True)
