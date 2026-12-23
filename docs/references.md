# Hearsay: references

Numbered as cited in [methodology.md](methodology.md) and [evaluation.md](evaluation.md). Each DOI was checked against Crossref.

## Data and platform

- [1] O'Neill, M., Vaziripour, E., Wu, J. and Zappala, D. (2016). Condensing Steam: Distilling the diversity of gamer behavior. *Proceedings of the 2016 Internet Measurement Conference (IMC '16)*, 81–95. https://doi.org/10.1145/2987443.2987489. Source of the BYU Steam crawl used for the offline sample.
- [14] Valve Corporation. Steam Web API documentation. https://partner.steamgames.com/doc/webapi_overview and https://developer.valvesoftware.com/wiki/Steam_Web_API. Endpoints used: ResolveVanityURL, GetFriendList, GetOwnedGames, GetPlayerSummaries.

## Network measures

- [3] Blondel, V. D., Guillaume, J.-L., Lambiotte, R. and Lefebvre, E. (2008). Fast unfolding of communities in large networks. *Journal of Statistical Mechanics: Theory and Experiment*, 2008(10), P10008. https://doi.org/10.1088/1742-5468/2008/10/P10008. The Louvain method, used for friend groups.
- [4] Freeman, L. C. (1977). A set of measures of centrality based on betweenness. *Sociometry*, 40(1), 35–41. https://doi.org/10.2307/3033543. Betweenness centrality.
- [5] Freeman, L. C. (1978). Centrality in social networks: Conceptual clarification. *Social Networks*, 1(3), 215–239. https://doi.org/10.1016/0378-8733(78)90021-7. Degree, closeness and betweenness.
- [6] Brandes, U. (2001). A faster algorithm for betweenness centrality. *Journal of Mathematical Sociology*, 25(2), 163–177. https://doi.org/10.1080/0022250X.2001.9990249. Exact betweenness, as computed offline.
- [7] Brandes, U. and Pich, C. (2007). Centrality estimation in large networks. *International Journal of Bifurcation and Chaos*, 17(7), 2303–2318. https://doi.org/10.1142/S0218127407018403. Betweenness from sampled source nodes, as used in live lookups.

## Ranking

- [2] Page, L., Brin, S., Motwani, R. and Winograd, T. (1999). The PageRank citation ranking: Bringing order to the web. Technical Report 1999-66, Stanford InfoLab. The random walk with restarts behind the live method.
- [8] Haveliwala, T. H. (2002). Topic-sensitive PageRank. *Proceedings of the 11th International Conference on World Wide Web (WWW '02)*, 517–526. https://doi.org/10.1145/511446.511513. PageRank biased towards a chosen starting set, here a single player.
- [9] Salton, G. and McGill, M. J. (1983). *Introduction to Modern Information Retrieval*. McGraw-Hill. Cosine similarity, used for taste overlap.

## Recommendation

- [10] Cremonesi, P., Koren, Y. and Turrin, R. (2010). Performance of recommender algorithms on top-N recommendation tasks. *Proceedings of the Fourth ACM Conference on Recommender Systems (RecSys '10)*, 39–46. https://doi.org/10.1145/1864708.1864721. Popularity as a strong top-N baseline, and top-N evaluation with held-out items.
- [11] Ma, H., Zhou, D., Liu, C., Lyu, M. R. and King, I. (2011). Recommender systems with social regularization. *Proceedings of the Fourth ACM International Conference on Web Search and Data Mining (WSDM '11)*, 287–296. https://doi.org/10.1145/1935826.1935877. Weighting friends by how alike their taste is.
- [15] Tang, J., Hu, X. and Liu, H. (2013). Social recommendation: A review. *Social Network Analysis and Mining*, 3(4), 1113–1133. https://doi.org/10.1007/s13278-013-0141-9. Overview of recommendation from social ties.

## Evaluation

- [16] Järvelin, K. and Kekäläinen, J. (2002). Cumulated gain-based evaluation of IR techniques. *ACM Transactions on Information Systems*, 20(4), 422–446. https://doi.org/10.1145/582415.582418. NDCG.
- [17] Efron, B. and Tibshirani, R. J. (1993). *An Introduction to the Bootstrap*. Chapman & Hall. Percentile bootstrap intervals.
- [18] Herlocker, J. L., Konstan, J. A., Terveen, L. G. and Riedl, J. T. (2004). Evaluating collaborative filtering recommender systems. *ACM Transactions on Information Systems*, 22(1), 5–53. https://doi.org/10.1145/963770.963772. Offline evaluation by hiding part of what users did, and its limits.

## Software

- [12] Hagberg, A. A., Schult, D. A. and Swart, P. J. (2008). Exploring network structure, dynamics, and function using NetworkX. *Proceedings of the 7th Python in Science Conference (SciPy 2008)*, 11–15. https://proceedings.scipy.org/articles/TCWV9851.
- [13] Harris, C. R. et al. (2020). Array programming with NumPy. *Nature*, 585(7825), 357–362. https://doi.org/10.1038/s41586-020-2649-2.

The API also uses FastAPI and httpx, and the site uses React and Vite, each under the MIT or BSD licence listed in its package.
