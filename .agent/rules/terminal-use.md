---
trigger: always_on
---

Before running any Python-related command, always activate my virtual environment using:
source .venv/Scripts/activate

Then:

- If the command is a Python package (pip, uvicorn, fastapi, alembic, etc.)  
  rewrite it as: python -m <package> <args>

Examples:
  pip install requests → python -m pip install requests
  uvicorn main:app --reload → python -m uvicorn main:app --reload
  alembic upgrade head → python -m alembic upgrade head

Always ensure environment activation happens first.

If you are unable to run any Terminal command ask the user to run after 1 try 