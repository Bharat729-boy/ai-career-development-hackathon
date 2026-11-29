# Pathfinder AI

Pathfinder AI is an AI-powered career guidance web application built with Streamlit that helps students move from career confusion to a structured, actionable growth plan by answering three core questions:
- **Where do I stand?** — Evaluates current profile, readiness score, strengths, and gaps.
- **What do I need?** — Highlights key skills, concepts, and tools required for the target role.
- **What do I do next?** — Provides a time-bound weekly roadmap, practical projects (from starter to capstone), interview preparation checklist, and an interactive progress tracker / readiness simulator.

## Demo Video
Watch the working project walkthrough on Google Drive:
https://drive.google.com/file/d/1XlaADg8I6-4zzUjuZeiWBty9zfs9FMpZ/view?usp=sharing

## Technologies & AI Integration
- **Frontend & App Framework:** Python, Streamlit
- **AI / LLM Integration:** Supports Gemini and OpenAI APIs configured at runtime via the sidebar (`core/llm.py`) without storing secret keys in the repository
- **Offline Demo & Fallback Engine:** Includes an offline demo mode (`demo.py`) and progress tracker (`tracker.py`) so users can explore roadmaps, projects, and readiness simulation smoothly even without an API key or during API rate/quota errors

## Setup & Run Locally
1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   streamlit run app.py


#Live App:
 https://ai-career-development-hackathon-anexhkizrezt2drv95yqkf.streamlit.app/
