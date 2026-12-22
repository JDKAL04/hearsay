// The write-up's numbers, read from results/ at build time so the page can't drift from them.
import byuJson from '../../results/byu.json'
import byuStats from '../../results/byu_sample_stats.json'
import ownJson from '../../results/own_network.json'
import ownStats from '../../results/own_network_stats.json'

export type Interval = { mean: number; low: number; high: number }
export type Scores = { 'hit@10': Interval; 'recall@10': Interval; 'ndcg@10': Interval; coverage: { value: number } }
export type Metric = 'hit@10' | 'recall@10' | 'ndcg@10'

export const METHODS = ['global_popularity', 'friend_popularity', 'course_formula', 'playtime_weighted', 'personalized_pagerank'] as const
export type Method = (typeof METHODS)[number]
export const METHOD_NAMES: Record<Method, string> = {
  global_popularity: 'Global popularity',
  friend_popularity: 'Friend popularity',
  course_formula: 'Course formula',
  playtime_weighted: 'Playtime‑weighted friends',
  personalized_pagerank: 'Personalized PageRank',
}

/** One plain sentence per method, finishing "ranked by <name>: …". */
export const METHOD_LINES: Record<Method, string> = {
  global_popularity: 'the games most played across the whole sample',
  friend_popularity: 'how many of your friends play each game',
  course_formula: 'a fixed sum of each friend’s network position over the friends who play a game',
  playtime_weighted: 'how much each friend plays a game compared with their other games, weighted by shared taste and network position',
  personalized_pagerank: 'a random walk that starts at you and moves through your friends to the games they play',
}

type Byu = {
  eligible: number; validation_size: number; test_size: number; k: number; hidden_share: number
  min_played: number; min_public_friends: number
  grid: { a: number[]; b: number[]; restart: number[] }
  params: { a: number; b: number; restart: number }
  methods: Record<Method, Scores>
  ablations: Record<'no_recency' | 'no_overlap' | 'no_position', Scores>
  'validation_ndcg@10': Record<string, number>
  live_method: Method
}
export const byu = byuJson as unknown as Byu
export const sample = byuStats
export const own = ownJson
export const ownNetwork = ownStats

export const int = (n: number) => n.toLocaleString('en-US')
export const dec = (n: number) => n.toFixed(3)
export const pct = (n: number) => `${(n * 100).toFixed(1)}%`
