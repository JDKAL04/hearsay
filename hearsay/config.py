"""Settings shared by the API."""
from .recommend import Params

# Chosen from results/byu.json (BYU validation split): personalized_pagerank had the best
# validation NDCG@10 (0.464 vs 0.452 playtime_weighted, 0.447 course_formula). The own
# network had 0 eligible users, so it did not vote. a=0.02 sits on the lower edge of the grid.
LIVE_METHOD: str = "personalized_pagerank"
PARAMS = Params(a=0.02, b=4.0, restart=0.3)

# Seconds. Visitor calls + friends phase + names stay under Vercel's 120 s maxDuration.
VISITOR_BUDGET = 25.0
FRIEND_BUDGET = 70.0
NAMES_BUDGET = 10.0
