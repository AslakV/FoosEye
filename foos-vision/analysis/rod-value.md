# What is the ball worth? (27 December 2026)

Asked for by Aslak: a very simple core evaluation. A goal is +1, a goal for the other team -1. How good is it to have the ball on each rod, and how well did each rod do in a match?
It starts from the doubles matches, as he asked. Singles has its own numbers.

The other two: [goalie-analysis.md](goalie-analysis.md) and [shooter-analysis.md](shooter-analysis.md).

## In short

- **3-rod +0.354, 5-rod +0.101, 2-rod and goalkeeper +0.034.** All are positive, so every rod is a good place to have the ball. When the other team has it, it is the same number with a minus.
- The number is simple to read: chance that we make the next goal minus chance that they do. With the ball on the 3-rod that is 67.7% to 32.3%.
- Every rod now gets points for every match: how many goals better or worse it was than an average rod with the same balls, with the ball and at stopping.
- Singles looks almost the same so far, but there are only 335 balls of it, against 1970 in doubles.

![What the ball is worth on each rod](pictures/v_table.png)

## How it is worked out

A rod does one of three things with a ball: it scores, a team mate gets it, or the other team gets it. FoosEye counted that for every ball in 50 doubles games.
What a team mate or an opponent can do with the ball is again the worth of that rod, so the numbers depend on each other in a circle. That gives three equations with three unknowns, and they are solved exactly:

    worth of a rod = goals - goals against + (share to a team mate x its worth) - (share to an opponent x its worth)

For the 3-rod: 0.382 goals, a little from balls that come back (+0.008), minus what the other team can do with the ones it wins (−0.037) = **+0.354**.

"A ball" is the time from when a rod gets the ball until another rod has it, or a goal. The 2-rod and the goalkeeper are counted as one, because the ball goes to and fro between them. Red and blue are counted together.

![Where the ball goes next](pictures/v_flow.png)

| Of 100 balls | goal | own 3-rod | own 5-rod | own defence | other defence | other 5-rod | other 3-rod | goal against |
|---|--:|--:|--:|--:|--:|--:|--:|--:|
| 3-rod | 38.2 | - | 6.9 | 3.9 | 37.3 | 9.5 | 4.2 | 0.0 |
| 5-rod | 2.3 | 39.6 | - | 3.5 | 20.0 | 26.3 | 8.2 | 0.1 |
| 2-rod + goalkeeper | 7.1 | 16.1 | 13.5 | - | 24.9 | 15.0 | 23.3 | 0.2 |

| The ball is on | Worth | Could also be | Next goal is ours | The simple way | Balls |
|---|--:|---|--:|--:|--:|
| 3-rod | **+0.354** | +0.303 to +0.409 | 67.7% | +0.341 ± 0.075 | 620 |
| 5-rod | **+0.101** | +0.079 to +0.126 | 55.0% | +0.085 ± 0.071 | 771 |
| 2-rod + goalkeeper | **+0.034** | +0.012 to +0.056 | 51.7% | +0.088 ± 0.083 | 579 |

*Could also be* is the range if other games had been counted (95%). *The simple way* uses no model at all: it only counts who made the next goal. It agrees within the luck, so the circle calculation can be trusted.

The third decimal is exact for these videos. With other games already the second one would move, as *Could also be* shows, so use the third to compare and not as a truth.

## What one action is worth

The difference between two places. This is what a rod gets points for.

| What happens | Worth in goals |
|---|--:|
| 3-rod: goal | +0.646 |
| 3-rod: stopped, the other defence has it | −0.387 |
| 5-rod: the pass reaches the 3-rod | +0.253 |
| 5-rod: lost to the other 5-rod | −0.202 |
| 5-rod: lost to the other defence | −0.134 |
| 5-rod: lost to the other 3-rod | −0.455 |
| 2-rod: goal | +0.966 |
| 2-rod: reaches the own 3-rod | +0.320 |
| 2-rod: reaches the own 5-rod | +0.067 |
| 2-rod: lost to the other 5-rod | −0.134 |
| 2-rod: lost to the other 3-rod | −0.387 |

## The points in a match

For every ball, the rod gets what it made of it minus what is normal there. The other team gets the same points with the opposite sign, and they go to the rod that had to stop it:

- balls from their 3-rod: our defence
- balls from their 5-rod: our 5-rod, and if it got past, our defence
- balls from their 2-rod: our 3-rod, then our 5-rod, then our defence

So all points together are always 0, and the points of a team follow the goals almost exactly (r = 0.99). They show **where** the goals were won or lost.

![What every rod earned in one match](pictures/v_match.png)

| Rod | Balls | Goals | Worth per ball | Average | With the ball | Stopping | Together | Luck |
|---|--:|--:|--:|--:|--:|--:|--:|--:|
| Red 3-rod | 38 | 13 | +0.331 | +0.354 | −0.87 | +2.57 | **+1.70** | ± 3.45 |
| Red 5-rod | 37 | 1 | +0.105 | +0.101 | +0.16 | +2.35 | **+2.51** | ± 2.30 |
| Red 2-rod + goalkeeper | 26 | 4 | +0.162 | +0.034 | +3.33 | +3.59 | **+6.92** | ± 3.31 |
| Blue 3-rod | 22 | 7 | +0.260 | +0.354 | −2.06 | −1.10 | **−3.16** | ± 2.60 |
| Blue 5-rod | 38 | 1 | +0.005 | +0.101 | −3.64 | +1.01 | **−2.63** | ± 2.21 |
| Blue 2-rod + goalkeeper | 25 | 0 | −0.079 | +0.034 | −2.81 | −2.53 | **−5.34** | ± 3.96 |

**Worth per ball** is the number to look at first: above 0 is good for the team, above *average* is better than others do. **Luck** is what chance alone usually does. A star in FoosEye means: probably more than luck.

Red won this one with its defence: it made 4 goals itself and stopped more than an average one. Red's 3-rod was just normal.

## Doubles and singles

The program sees by itself what is played: in doubles a team often holds all four rods at once (64 to 98% of the time in these videos), in singles never (at most 1%). All 57 games came out right, checked by Claude in pictures.

| The ball is on | Doubles | Singles, counted | Could also be | Singles, used in the program |
|---|--:|--:|---|--:|
| 3-rod | +0.354 | +0.292 | +0.158 to +0.442 | +0.321 |
| 5-rod | +0.101 | +0.103 | +0.054 to +0.153 | +0.103 |
| 2-rod + goalkeeper | +0.034 | +0.045 | −0.063 to +0.159 | +0.037 |

So few singles were counted (7 games, most of them from one match) that the program mixes in 100 balls of doubles for each rod. Singles, of 100 balls:

| Of 100 balls | goal | own 3-rod | own 5-rod | own defence | other defence | other 5-rod | other 3-rod | goal against |
|---|--:|--:|--:|--:|--:|--:|--:|--:|
| 3-rod | 32.7 | - | 9.7 | 6.2 | 33.6 | 9.7 | 8.0 | 0.0 |
| 5-rod | 3.7 | 40.4 | - | 6.6 | 16.9 | 25.0 | 7.4 | 0.0 |
| 2-rod + goalkeeper | 10.5 | 11.6 | 24.4 | - | 10.5 | 10.5 | 31.4 | 1.2 |

## Is control different from a touch?

Yes. Many balls only bounce by. Held for at least 1 second, the 3-rod scores 41.8 of 100, close to the 45% Aslak guessed.

| The ball is on | All balls | Held shorter than 1 s | Held 1 s or longer | Goals of 100, held 1 s or longer |
|---|--:|--:|--:|--:|
| 3-rod | +0.354 | +0.067 | +0.393 | 41.8 |
| 5-rod | +0.101 | −0.014 | +0.128 | 1.9 |
| 2-rod + goalkeeper | +0.034 | −0.109 | +0.054 | 7.1 |

## What is worth training?

Two equal teams win 50 of 100 games to 5. One team gets better at one thing, by 10 of every 100 balls:

![What is worth training](pictures/v_train.png)

| Better by 10 of every 100 balls | Share of the goals | Games to 5 won, of 100 |
|---|--:|--:|
| Defence: stops 10 more balls of the other 3-rod | 55.6% | 64.6 |
| 3-rod: 10 more are goals | 54.5% | 62.1 |
| 2-rod: 10 more are goals | 54.2% | 61.3 |
| 5-rod: stops 10 more passes of the other 5-rod | 52.5% | 56.8 |
| 5-rod: 10 more reach the 3-rod | 52.4% | 56.5 |
| 2-rod: 10 more reach the 5-rod or 3-rod | 51.3% | 53.4 |

Ten of 100 is a small step for the 3-rod (38.2 to 48.2) and a big one for the 2-rod (7.1 to 17.1).

## How many balls until it means something?

How many balls are needed until half of the difference between two teams is skill and not luck, in doubles:

| | With the ball | Stopping |
|---|--:|--:|
| 3-rod | 13 | 26 |
| 5-rod | 36 | no difference seen yet |
| 2-rod + goalkeeper | 108 | 34 |

A 3-rod gets about 6 balls in a game. So its number means something after 2 or 3 games, the others need a whole match or more.

## All matches

Only matches with at least 60 balls. In goals, compared with an average rod with the same balls.

| Match | Kind | Games | Goals red - blue | Red 3-rod | Red 5-rod | Red defence | Blue 3-rod | Blue 5-rod | Blue defence |
|---|---|--:|--:|--:|--:|--:|--:|--:|--:|
| 2015, part a, from 5:34 | singles | 5 | 20 - 23 | +4.17 ± 3.56 | −0.47 ± 2.58 | −7.34 ± 4.43 * | −0.24 ± 2.89 | +2.52 ± 2.41 | +1.37 ± 4.21 |
| 2019, part b, from 0:24 | doubles | 4 | 18 - 8 | +1.70 ± 3.45 | +2.51 ± 2.30 | +6.92 ± 3.31 * | −3.16 ± 2.60 | −2.63 ± 2.21 | −5.34 ± 3.96 |
| 2025, part c, from 0:00 | doubles | 4 | 9 - 8 | +4.01 ± 2.22 * | −0.54 ± 1.42 | −1.79 ± 2.75 | −1.24 ± 2.10 | +1.40 ± 1.45 | −1.85 ± 2.57 |
| 2025, part c, from 22:02 | doubles | 3 | 3 - 16 | −6.31 ± 2.76 * | −4.41 ± 2.04 * | −3.32 ± 3.66 | +2.62 ± 2.84 | +2.17 ± 1.95 | +9.26 ± 3.32 * |
| 2025, part c, from 55:36 | doubles | 4 | 12 - 17 | +0.64 ± 2.20 | −1.71 ± 2.02 | −4.23 ± 3.11 | +6.09 ± 2.24 * | +1.94 ± 2.26 | −2.73 ± 3.06 |
| 2026 April, part d00, from 0:00 | doubles | 3 | 4 - 11 | −1.90 ± 2.05 | −1.24 ± 1.34 | −4.32 ± 2.72 | +5.84 ± 2.13 * | −0.69 ± 1.24 | +2.31 ± 2.47 |
| 2026 April, part d02, from 0:00 | doubles | 2 | 8 - 6 | −0.95 ± 1.93 | −0.27 ± 1.54 | +3.62 ± 2.77 | +0.72 ± 2.58 | −0.17 ± 1.77 | −2.95 ± 2.66 |
| 2026 April, part d03, from 7:10 | singles | 1 | 1 - 8 | −3.63 ± 2.05 | +0.41 ± 1.40 | −4.07 ± 2.55 | +3.80 ± 2.36 | −0.28 ± 1.14 | +3.77 ± 1.81 * |
| 2026 April, part d05, from 0:00 | doubles | 2 | 6 - 9 | −0.87 ± 2.04 | −0.11 ± 1.45 | −3.03 ± 2.92 | +0.53 ± 2.51 | +0.91 ± 1.38 | +2.58 ± 2.56 |
| 2026 December, part e00, from 4:20 | doubles | 2 | 6 - 3 | +0.20 ± 2.46 | −0.87 ± 1.28 | +1.95 ± 2.52 | −3.06 ± 2.27 | +1.73 ± 1.36 | +0.04 ± 2.74 |
| 2026 December, part e02, from 10:28 | doubles | 1 | 2 - 1 | −5.94 ± 2.09 | −0.35 ± 1.59 | +7.44 ± 2.35 * | −5.44 ± 2.08 * | +1.04 ± 1.66 | +3.25 ± 2.23 |
| 2026 December, part e03, from 7:09 | doubles | 1 | 8 - 5 | +0.07 ± 1.99 | +0.53 ± 1.53 | +2.58 ± 2.43 | −1.10 ± 1.73 | −0.38 ± 1.48 | −1.68 ± 2.86 |
| 2026 December, part e05, from 10:09 | doubles | 1 | 4 - 5 | +0.24 ± 1.93 | +0.18 ± 1.21 | −1.20 ± 2.19 | +0.61 ± 1.60 | +0.01 ± 1.23 | +0.17 ± 2.18 |
| 2026 December, part e06, from 0:46 | doubles | 3 | 11 - 3 | −1.57 ± 2.76 | +3.75 ± 1.63 * | +6.87 ± 2.59 * | −4.42 ± 1.81 * | −3.56 ± 1.52 * | −1.08 ± 3.34 |
| 2026 December, part e08, from 0:00 | doubles | 4 | 15 - 5 | +4.83 ± 2.77 * | +4.34 ± 1.83 * | +1.10 ± 2.23 | −1.09 ± 1.66 | −2.95 ± 1.67 * | −6.23 ± 3.34 * |
| 2026 December, part e10, from 6:26 | doubles | 2 | 9 - 5 | +2.91 ± 2.16 | +1.05 ± 1.56 | +0.04 ± 2.34 | −1.77 ± 1.94 | −1.14 ± 1.59 | −1.09 ± 2.72 |
| 2026 December, part e11, from 0:00 | doubles | 3 | 8 - 10 | +1.68 ± 2.27 | −0.55 ± 1.63 | −2.54 ± 2.84 | +0.29 ± 2.06 | −0.34 ± 1.61 | +1.46 ± 2.68 |

## Limits

- The opponent is in the numbers: a 3-rod looks better against a weak goalie.
- Where the ball goes next only depends on the rod in this model, not on how it lies, who plays or the score.
- Average means the average of these videos. They show club and tournament players, so a beginner will mostly get minus points.
- 51 balls (2%) ended with a stop in play and are not counted.
- After a goal the other team has the ball on its 5-rod, which is worth 0.101 to it. That is left out, so that a goal is simply 1.

## In the program

| Where | What |
|---|---|
| Analytics and the review of a saved game, tab *Earned* | the points of every rod, for this game, this match or everything |
| Point at a rod | worth of the ball there and its points so far |
| Report of every match | table "What the rods earned" |
| `python fooseye.py value` | the tables behind it. With saved games behind it: counted in your own games |
| `foos/value.py`, `foos/rod_values.json` | the calculation, and the counted table |
| `analysis/balls.csv` | all 2356 balls: who had it, how long, where it went |
| `python tests/check_value.py` | checks it, also by letting the ball run by dice |
