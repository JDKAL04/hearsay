"""Settings shared by the API."""
from .recommend import Params

# Chosen from results/byu.json (BYU validation split): personalized_pagerank had the best
# validation NDCG@10 (0.464 vs 0.452 playtime_weighted, 0.447 course_formula). The own
# network had 0 eligible users, so it did not vote. Only `restart` affects the live PageRank
# method; a and b come from the playtime_weighted tuning, so a=0.02 sitting on the lower edge
# of its grid matters only for that method.
LIVE_METHOD: str = "personalized_pagerank"
PARAMS = Params(a=0.02, b=4.0, restart=0.3)

# Seconds. Visitor calls + friends phase + names stay under Vercel's 120 s maxDuration.
VISITOR_BUDGET = 25.0
FRIEND_BUDGET = 70.0
NAMES_BUDGET = 10.0

# Live lookups per instance per UTC day (~200 Steam calls each; Steam allows ~100k/day per key).
DAILY_LOOKUP_CAP = 300
