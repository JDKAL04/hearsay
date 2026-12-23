# Product

<!-- impeccable:product-schema 1 -->

Written by an unattended build agent from the design spec (`docs/superpowers/specs/2026-12-22-hearsay-design.md`) and the task brief; no interview took place. Facts marked *(inferred)* were not confirmed by the owner.

## Platform

web

## Users

- Steam players curious what to play next, who paste their own profile link and want suggestions they can trust because they come from people they know.
- People reviewing the owner's portfolio (a social-and-information-networks data-science project), who mostly use the demo and the write-up to judge the method. *(inferred: the second audience is at least as frequent as the first)*

## Product Purpose

Hearsay recommends Steam games from how a person's friends play: which friends play a game, how much, how recently, and where those friends sit in the person's friend network. Success is a suggestion list a visitor can check against what they know about their friends, plus an honest view of the network behind it.

## Positioning

Every suggestion is explained by named friends and their playtime ("Arjun plays it 140 h, 12 h in the last two weeks"), and by classical network measures (degree, closeness, betweenness, friend groups). No trained models, no store data beyond a link to the Steam page.

## Operating Context

- Live lookup: the visitor pastes a profile link; the server reads up to 100 direct friends and their friend lists through the Steam Web API. Takes several seconds; private friends are skipped and counted.
- Demo: a made-up network of players, so anyone can see it working without a Steam account.
- A method and results write-up (`#how`), numbers imported from `results/` at build time.

## Capabilities and Constraints

- Pages: landing (no hash, default), try it (`#try`), demo (`#demo`), how it works (`#how`, sections `#how-…`).
- Errors arrive from the API as plain sentences (bad profile, not found, private friend list, no friend data, Steam down, rate-limited).
- Never stores or logs a visitor's lookup; no analytics, trackers or external font CDNs.
- Owned games are never recommended.

## Brand Commitments

- Name: Hearsay.
- Never add advice beyond the suggestions themselves. *(inferred from the owner's other projects)*
- Animation everywhere, scroll reveals included, and dark mode by default with bright, contrasting colours (owner's request, 2026-12-23). An earlier note said the owner disliked decorative scroll and slide animations; this request replaces it for Hearsay.

## Evidence on Hand

- Demo network from `hearsay/demo.py` (made-up players and games; label it as made up).
- Evaluation results in `results/` (used by the landing page and the write-up).
- No testimonials, user counts or press; never invent them.

## Product Principles

1. Explain every suggestion through the visitor's own friends.
2. Say what was skipped and why (private friends, unfetched friends).
3. Plain sentences over jargon; each network measure gets one sentence.
4. Privacy by construction: nothing about a lookup is kept.

## Accessibility & Inclusion

Lighthouse 100 for accessibility, best practices and SEO; keyboard and screen-reader access including a list alternative to the network drawing; `prefers-reduced-motion` respected; dark and light both readable.
