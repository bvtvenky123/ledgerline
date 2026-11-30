"""Report which credentials are present WITHOUT printing values."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.config import get_settings
s = get_settings()
for k, present in s.presence_report().items():
    print(f"{k}: {'present' if present else 'missing'}")
print(f"OPENAI_MODEL={s.openai_model} OPENAI_JUDGE_MODEL={s.openai_judge_model} LIVE_CALLS_ENABLED={s.live_calls_enabled} "
      f"BUDGET_CEILING_USD={s.budget_ceiling_usd} LANGFUSE_BASE_URL={s.langfuse_base_url}")
