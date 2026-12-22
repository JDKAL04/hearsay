"""Settings shared by the API. Placeholders until the evaluation picks the winner (Task 10)."""
from .recommend import Params

LIVE_METHOD: str = "playtime_weighted"
PARAMS = Params()

# Seconds. Visitor calls + friends phase + names stay under Vercel's 120 s maxDuration.
VISITOR_BUDGET = 25.0
FRIEND_BUDGET = 70.0
NAMES_BUDGET = 10.0
