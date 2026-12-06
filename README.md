# The Hot Hand in College Basketball

Do shooters get "hot"? This project tests that with every three-point attempt in NCAA Division I
men's basketball that ESPN logged from 2005–06 through 2025–26: about **3.8 million shots** in
**119,516 games**. It models each player's makes and misses as a Markov chain and checks whether
their chance of making a three depends on how their last one, two or three shots went.

![Hot hand effect for every player with at least 50 attempts](images/hot_hand_scatter.png)

Each dot is one player at one order: x is the hot hand effect, y is the number of attempts. Filled
dots are significant at p < 0.05. Download and open
[`hot_hand_scatter.html`](hot_hand_scatter.html) for the interactive version, with hover details
and filters.

## Method

1. **Find games.** For every day from November 1 to April 15 of each season, list that day's games
   from ESPN's API → `data/game_ids.json`.
2. **Build shot strings.** Read each game's play-by-play and record each player's three-point
   attempts in order, as `1` for a make and `0` for a miss. A player's shots from every game and
   season are joined into one string → `data/shot_strings.json`.
3. **Test for streaks.** For every player with at least 50 attempts, fit Markov chains of order 1,
   2 and 3:

   | Order | Compares the chance of a make after… |
   | --- | --- |
   | 1 | a make vs. a miss |
   | 2 | two makes vs. two misses |
   | 3 | three makes vs. three misses |

   The **hot hand effect** is the difference between the two make rates. A chi-squared test on the
   2×2 table of makes and misses gives its p-value → `data/hot_hand_results.json`.
4. **Chart.** Flatten the results to one row per player and order, and draw the interactive
   scatter.

## Results

15,505 players had at least 50 three-point attempts.

| Order | Average effect | Players with a positive effect | Significant at p < 0.05 |
| --- | --- | --- | --- |
| 1 | −0.7 points | 46.2% | 509 of 15,505 (3.3%) |
| 2 | −2.8 points | 42.6% | 369 of 15,456 (2.4%) |
| 3 | −8.4 points | 36.3% | 175 of 14,388 (1.2%) |

(Effects are in percentage points of make probability. At orders 2 and 3, some players never had
the streaks needed for the test.)

- **No sign of a widespread hot hand.** If streaks didn't matter at all, chance alone would make
  about 5% of players significant. Fewer than that are, at every order.
- **The negative averages are mostly a statistical bias, not a "cold hand".** In a finite string
  of shots, the make rate right after a streak is biased downward, and more so for longer streaks
  and players with fewer shots (Miller & Sanjurjo, 2018). That's why the average falls as the
  order rises.
- **Pooled across all players**, the make rate is 34.65% after a make and 34.19% after a miss.
  That 0.46-point gap is what you'd expect even without a hot hand: good shooters make more
  threes, so more of the "after a make" shots come from them.

### Caveats

- Shot strings run across games and seasons, so a "streak" can span two games.
- Players are matched by name, so different players with the same name are merged.
- ESPN's play-by-play is much thinner in older seasons: about 8 logged three-point attempts per
  game in 2005–06, against 46 in 2025–26.
- The p-values are per player, with no correction for testing 15,505 players.

## Running it

Requires Python 3.10 or later.

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows; on macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

python hot_hand.py       # analysis → data/hot_hand_results.json
python scatter_data.py   # → data/scatter_data_order{1,2,3}.json
python scatter_chart.py  # → hot_hand_scatter.html
```

`hot_hand.py` uses the cached `data/game_ids.json` and `data/shot_strings.json` when they exist,
so a rerun takes about 30 seconds. Delete them to download everything again from ESPN. That makes
over 100,000 requests and takes hours.

## Files

| File | What it does |
| --- | --- |
| [`hot_hand.py`](hot_hand.py) | Downloads game IDs and play-by-play from ESPN, builds shot strings, and runs the Markov chain tests |
| [`scatter_data.py`](scatter_data.py) | Turns the results into one scatter file per order, optionally with ESPN headshot URLs |
| [`scatter_chart.py`](scatter_chart.py) | Writes the interactive scatter chart as a single HTML file |
| `data/` | Cached game IDs, shot strings, results and scatter data |
| [`hot_hand_scatter.html`](hot_hand_scatter.html) | The interactive chart |

Data comes from ESPN's public but unofficial API, which can change without notice.
