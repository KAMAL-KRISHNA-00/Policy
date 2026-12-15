# Conflict review crew

This CrewAI demo runs separately from the PolicyClash backend and only reads its conflict endpoints.

```powershell
cd crew
py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env # add GROQ_API_KEY
python conflict_crew.py
python check_citations.py
```

Keep the backend running at `http://localhost:8000`. `action_plan.md` is written in this folder.
