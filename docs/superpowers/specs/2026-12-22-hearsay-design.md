# Hearsay: game recommendations from how your friends play

Design, 22 December 2026. Rebuild of the CSD363 (Social and Information Networks) course project "Game Recommendation System Based on Friends' Preferences" as a portfolio piece. Everything is written new; none of the old code (including the MIT-licensed `steam-friends` crawler by meepen) is reused, and the old report's evaluation numbers are not used anywhere.

## Intent and why

A visitor pastes their Steam profile link and gets games they haven't played that they would probably enjoy, judged by how their friends actually play: hours, recent play, overlap with the visitor's own taste, and where those friends sit in the network. Each suggestion explains itself.

It is a data-science project first. The network analysis is how the app decides whose habits to trust, and the README is a short write-up: question, data, methods, results, limits. The results must be real and repeatable.

## Goals

- Recommendations for a real Steam account, with a plain reason for each (which friends, how much they play it, why those friends count).
- A view of the visitor's friend network: who is central (degree, closeness, betweenness, each explained in a sentence), friend groups (community detection), and how each fed into the suggestions.
- A demo network of made-up players, so anyone can see it working without a Steam account or a public profile.
- An honest offline evaluation comparing several recommenders on two datasets (below), with uncertainty shown.
- Hosted on Vercel like the other projects, with a GitHub repo and README in the same style.

## Non-goals

- No accounts, logins or saved history.
- No game store data beyond names (no prices, no buying links beyond a link to the Steam page).
- No machine-learned models that need training infrastructure (no GNNs); classical network methods only.
- Live lookups use the visitor's direct friends only, not friends of friends' libraries (too many API calls per request). They do fetch each friend's own friend list, to learn which of the visitor's friends know each other (one extra call per friend).

## Anti-goals (would make it a failure even if it works)

- Publishing anyone's data: no raw Steam data, IDs or names from the datasets or from the owner's network in the repo, the site or screenshots.
- Storing or logging what a visitor looked up.
- Claiming results that the evaluation does not show, or quoting the old report's numbers.
- Asking visitors for a Steam API key.

## Data

1. **BYU Steam dataset** (O'Neill, Wu, Vaziripour, Zappala, "Condensing Steam", IMC 2016): about 109 million accounts with friendships, owned games, total and two-week playtime, game titles and genres. Original site is gone; a copy is on the Internet Archive (`academictorrents_eba3b48fcdaa9e69a927051f1678251a86a546f3`, `steam.sql.gz`, 18.3 GB), being downloaded to `C:\Users\jaide\Data\steam` (outside OneDrive). No licence is stated: cite the paper, never redistribute any of it, publish only aggregate results.
   - From it, extract a connected sample: snowball (breadth-first) samples from several random seed users with public game data, a few thousand to tens of thousands of users, with their friend edges, owned games and playtime. The sampling method and its bias get described in the write-up.
2. **The owner's own network, collected live** through the Steam Web API: the owner and friends, and friends of friends, public profiles only. Needs the owner's Steam API key (in a local `.env`, never printed or committed) and SteamID. Kept on the owner's computer only; published only as aggregate results. It shows whether the 2016 results hold for 2026 players.
3. **Made-up demo network**: generated players, friendships and libraries with plausible structure (friend groups that share game tastes, a few central players). Used by the site's demo, the screenshots and the tests. It cannot prove anything about the methods and the write-up says so.

## Methods

Graph: undirected friendship graph between users; bipartite user-game graph weighted by playtime.

Per-friend signals (for a target user):
- playtime of a game relative to that friend's own typical playtime (so heavy players don't dominate);
- recent play (two-week playtime);
- taste overlap with the target (similarity of the two users' playtime profiles over shared games);
- network position: degree, closeness and betweenness centrality, same community (Louvain).

Recommenders compared:
1. Global popularity (most-played games overall), a baseline.
2. Friend popularity (how many friends own it), a baseline.
3. The original course formula: per friend, 1·closeness + 0.7·degree + 1·betweenness + 1·same-community, summed over friends who own the game.
4. Playtime-weighted friends: friends' relative playtime weighted by taste overlap and network position (the new method).
5. Personalized PageRank (random walk with restart from the target over the friend and user-game graph).

The view the methods see is the target's ego network: the target, their friends, and the friendships among those friends, with the friends' libraries. Centrality and communities are computed on that view, in the live app and in the evaluation alike, so the published numbers describe what visitors get.

Owned games: anything the target owns, played or not, is never recommended. "Played" means more than zero minutes.

Which method the site uses (decided by the owner, before any results): the explainable method (3, 4 or 5) that scores best on a separate validation split becomes the live recommender. Global popularity and friend popularity are comparisons only, because they can't explain a suggestion through the visitor's friends. The write-up states plainly how every method ranked, including when the new method (4) is not the best. Explanations are built for each of 3, 4 and 5, so whichever wins can explain itself.

Evaluation: for each test user with enough played games and enough friends with public data, hide a share of the games they have actually played (weighted towards games they played a lot), ask each method for the top 10, and measure hit rate@10, recall@10 and NDCG@10, plus how many distinct games each method recommends (coverage). Bootstrap confidence intervals over users. Ablations for method 4 (drop each signal in turn). Run on both datasets; report both.

## How it's built (decided)

- **One recommender, in Python.** The analysis, evaluation and the live API all use the same Python package (NetworkX, pandas/NumPy). The tested code is the code visitors use.
- **API:** FastAPI as a Vercel Python function. Steam API key held on the server. Input: a profile link, vanity name or SteamID64. It fetches friends, their owned games and recent play, builds the graph, scores, and returns recommendations plus the network data. Nothing is written to disk or logged beyond errors without IDs.
- **Site:** Vite + React, designed with the design skill (scroll-led storytelling pages). The landing page and the method/results write-up use it; the "try it" tool itself stays a quick, plain page. The design skill is never credited or linked anywhere.
- **Pages:** landing; try it (paste link, see recommendations and the network view); demo (made-up network, no login); method and results (the write-up, with charts).
- Repo `JDKAL04/hearsay` (public, MIT), new folder `Projects/hearsay`. The old `Game Recommendation  System` folder stays untouched as the owner's archive.

## Constraints

- Steam Web API: 100,000 calls a day per key; private friend lists or game details return nothing, so private friends are skipped and the page says how many.
- Vercel function time limit (300 s by default); a lookup must finish well inside it, so cap the friends fetched per lookup and fetch in parallel.
- The BYU file is 18.3 GB compressed; extraction must stream it, not load it.
- Free tiers only.

## Left to the builder

- The exact sampling sizes, test-user thresholds and hidden-game share, chosen so the numbers are stable and stated in the write-up.
- Weights inside method 4, tuned on a validation split, never on the test split.
- The demo network generator's details.
- Visual design within the design skill's approach, following the owner's other sites' standards (accessibility, Lighthouse, reduced motion).

## Approaches considered

1. **One Python codebase, with a Python API and a Vite + React site (chosen).** The recommender exists once, so the published results describe what visitors use; the design skill works with a Vite + React front end.
2. Python for analysis, Next.js for the site, as in Knack. Slick, but the recommender would be written twice and could drift from what was evaluated. The owner first leaned this way for the design skill, which approach 1 also allows.
3. Python analysis plus a static site of pre-computed results. Simplest, but visitors couldn't get their own recommendations, which is the main point.

## Calls made in this design (for the owner to check)

- Live lookups and the evaluation both use the ego-network view (friends plus the links among them), so the tested setup matches the live one.
- Owned-but-unplayed games are never recommended; "played" means more than zero minutes.

- The name **Hearsay** and the folder `Projects/hearsay`.
- Live lookups use direct friends only.
- The write-up and the evaluation cover both datasets; the site's numbers come from the evaluation, never from the old report.
