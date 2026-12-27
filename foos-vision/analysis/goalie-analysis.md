# Goalie analysis (27 December 2026)

Asked for by Aslak: find where a defence is weak against the 3-rod, to teach what to look for and what to shoot at. Later live in a match.

**Contents**: [In short](#in-short) · [Where is the goal open?](#where-is-the-goal-open) · [Scores](#scores) · [The race](#the-race) · [Traps](#traps) · [Changing man](#when-the-2-rod-changes-man) · [Does it give goals?](#does-it-give-goals) · [Every goalie](#every-goalie) · [All numbers](#all-numbers) · [Limits](#limits)

The other side of the same possessions: [shooter-analysis.md](shooter-analysis.md). Page to play with: "Reading the goalie", https://claude.ai/artifact/MAWqQerznAfRahZECnxBkZ

## In short

| What | Result |
|---|---|
| Material | 868 possessions of the 3-rod in five videos, 106 minutes, 21 goalies with enough material |
| Weakest spots | the posts, for 19 of 21 goalies |
| Best time | the first 3 seconds, spots 2, 3 and 4 are 6 to 9 points more open than later |
| Racing goalies | 10 of 21, and they start late: about 0.15 s after the ball |
| Open goal for a shooter who shoots anywhere / knows the habits / and waits | 47% / 69% / 77% |
| Goals at the spot the analysis calls best / at other spots | 52% / 41% |
| Adaption | not seen |

Who defends was judged by Claude from sleeves and gloves, **not checked by Aslak**. Spots are seen from the shooter: 1 is the post nearest to him, 5 the far post.

## Where is the goal open?

![How often each spot is open, by seconds](pictures/g_open.png)

| Seconds | 5 far post | 4 far half | 3 centre | 2 near half | 1 near post | Goalies |
|---|--:|--:|--:|--:|--:|--:|
| always | 66% | 48% | 38% | 40% | 61% | 21 |
| 0-3 | 67% | 53% | 42% | 45% | 60% | 21 |
| 3-6 | 67% | 45% | 37% | 36% | 63% | 21 |
| 6-9 | 67% | 45% | 31% | 35% | 60% | 19 |
| 9-12 | 64% | 44% | 36% | 38% | 57% | 13 |
| 12-16 | 69% | 51% | 31% | 35% | 51% | 7 |

18 of 21 goalies are more open in the first 3 seconds than later. For 14 of them some spot differs by more than chance.

![Open goal for five kinds of shooters](pictures/g_habits.png)

## Scores

Asked for by Aslak: coverage, randomness, race and adaption. 0 to 100, 50 is the average of the 21 goalies, 15 points are one step by which goalies really differ.

![Scores of all 21 goalies](pictures/g_scores.png)

| Score | What it counts | Same goalie in two halves (1 = the same) |
|---|---|---|
| Goal coverage | How much of the goal is closed while the shooter waits. Spots count by how often they are shot at: 20, 19, 17, 17, 27% for 1 to 5 | 0.91 |
| Hard to read | How little it helps a shooter to know the habits. More random timing gives a higher score | 0.87 |
| Race | How far goalkeeper and 2-rod get towards the shot 0.27 s after the ball starts to run. Joins how often, how early and how fast | 0.72 |
| Total (added by Claude) | How often the goal is closed for a shooter who knows this goalie | from the others |
| Adaption | Is a spot closed more after it got twice its share of the shots? In points. **No score yet**: over all goalies 0.0 points, luck gives up to 1.2 | cannot be told |

![Scores against goals let in](pictures/g_link.png)

None of the scores goes together clearly with fewer goals yet. A perfect link would be −1, no link 0: coverage −0.25, hard to read −0.16, race −0.19, total −0.10. All of these can be luck, because there are only 6 to 52 shots for each goalie.

## The race

![Movement towards the shot after the ball starts to run](pictures/g_race.png)

A run-up of 6 cm is hit after 0.14 s, before any goalie moves with it. So short run-ups beat a racer, long ones give the time.

![When the ten racing goalies start](pictures/g_starts.png)

Together 0.15 s (0.14 to 0.17). Add about 0.03 s, because the first 4 mm of the run cannot be seen. That fits Aslak's "0.2 s at best". The program uses what each goalie did, not one general start time.

## Traps

![Spots that stand open but are closed when the ball arrives](pictures/g_traps.png)

## When the 2-rod changes man

![Where the goalkeeper goes when the 2-rod changes man](pictures/g_change.png)

The two at the top follow in three of four changes or more, and went the other way only once each. Others have no clear pattern.

## Does it give goals?

![Goals by how good the chosen spot was](pictures/g_forecast.png)

A first sign that the analysis is worth goals: the best spot gave 13 points more than the others inside each shooter, by luck in about 1 of 100 cases. The other four are not in order, so this is not proven. It has not been tried by a shooter who follows it.

![Goals when the spot was open or closed](pictures/g_hole.png)

A hole that is open when it is seen gives no more goals. It must still be open just after the start.

## Every goalie

The clearest sign for each goalie. It says how often the spot was open when it looked like this, against usually.

| Goalie | When you see | Shoot at | Open | Usually |
|---|---|---|--:|--:|
| [2015 final, right side](#2015-final-right-side) | goalkeeper: near, man of the 2-rod: near, time: 0-3 s | 5 far post | 79% | 52% |
| [2015 final, left side](#2015-final-left-side) | goalkeeper: far, 2-rod moves: not, ball: far | 1 near post | 93% | 59% |
| [2019, left side](#2019-left-side) | man of the 2-rod: near, 2-rod moves: far, ball: middle | 1 near post | 94% | 73% |
| [2025, right side, from 0:22](#2025-right-side-from-022) | ball: near | 1 near post | 69% | 37% |
| [2025, left side, from 0:22](#2025-left-side-from-022) | 2-rod moves: far, time: 0-3 s, ball: near | 5 far post | 93% | 66% |
| [April 2026, right side, from 0:00](#april-2026-right-side-from-000) | 2-rod moves: far, time: 3-6 s | 5 far post | 89% | 80% |
| [April 2026, right side, from 0:31](#april-2026-right-side-from-031) | 2-rod moves: near, change of man: just now, rod slid near, time: 3-6 s | 5 far post | 78% | 47% |
| [April 2026, right side, from 1:04](#april-2026-right-side-from-104) | man of the 2-rod: far, 2-rod moves: near, ball: middle | 1 near post | 97% | 84% |
| [April 2026, right side, from 1:24](#april-2026-right-side-from-124) | goalkeeper: middle, ball: far | 5 far post | 78% | 41% |
| [April 2026, left side](#april-2026-left-side) | goalkeeper: far, man of the 2-rod: middle, time: 3-6 s | 1 near post | 91% | 72% |
| [Dec 2026, left side, checked shirt](#dec-2026-left-side-checked-shirt) | man of the 2-rod: far, 2-rod moves: not, ball: near | 5 far post | 88% | 64% |
| [Dec 2026, right side, black wristband](#dec-2026-right-side-black-wristband) | goalkeeper: near, time: 0-3 s, ball: far | 5 far post | 92% | 57% |
| [Dec 2026, right side, white T-shirt](#dec-2026-right-side-white-t-shirt) | man of the 2-rod: near, goalkeeper moves: far, ball: near | 5 far post | 90% | 69% |
| [Dec 2026, left side, dark red shirt](#dec-2026-left-side-dark-red-shirt) | goalkeeper moves: far, change of man: none for 2 s, ball: middle | 1 near post | 77% | 57% |
| [Dec 2026, left side, green print](#dec-2026-left-side-green-print) | goalkeeper: far, time: 0-3 s, ball: far | 1 near post | 99% | 59% |
| [Dec 2026, right side, from 0:00](#dec-2026-right-side-from-000) | goalkeeper: far, goalkeeper moves: not | 1 near post | 67% | 48% |
| [Dec 2026, right side, from 0:15](#dec-2026-right-side-from-015) | goalkeeper moves: far | 1 near post | 83% | 61% |
| [Dec 2026, left side, from 0:15](#dec-2026-left-side-from-015) | man of the 2-rod: far, goalkeeper moves: not, ball: far | 1 near post | 99% | 92% |
| [Dec 2026, right side, from 0:49](#dec-2026-right-side-from-049) | goalkeeper: middle, ball: middle | 5 far post | 96% | 84% |
| [Dec 2026, left side, from 0:49](#dec-2026-left-side-from-049) | man of the 2-rod: near, ball: far | 1 near post | 85% | 59% |
| [Dec 2026, left side, from 1:06](#dec-2026-left-side-from-106) | goalkeeper moves: near | 1 near post | 73% | 56% |

### 2015 final, right side

![Sheet of the goalie 2015 final, right side](goalies/2015_final_right_side.png)

More: [report](goalies/2015_final_right_side.txt) · [numbers](goalies/2015_final_right_side.json)

### 2015 final, left side

![Sheet of the goalie 2015 final, left side](goalies/2015_final_left_side.png)

More: [report](goalies/2015_final_left_side.txt) · [numbers](goalies/2015_final_left_side.json)

### 2019, left side

![Sheet of the goalie 2019, left side](goalies/2019_left_side.png)

More: [report](goalies/2019_left_side.txt) · [numbers](goalies/2019_left_side.json)

### 2025, right side, from 0:22

![Sheet of the goalie 2025, right side, from 0:22](goalies/2025_right_side_from_0_22.png)

More: [report](goalies/2025_right_side_from_0_22.txt) · [numbers](goalies/2025_right_side_from_0_22.json)

### 2025, left side, from 0:22

![Sheet of the goalie 2025, left side, from 0:22](goalies/2025_left_side_from_0_22.png)

More: [report](goalies/2025_left_side_from_0_22.txt) · [numbers](goalies/2025_left_side_from_0_22.json)

### April 2026, right side, from 0:00

![Sheet of the goalie April 2026, right side, from 0:00](goalies/April_2026_right_side_from_0_00.png)

More: [report](goalies/April_2026_right_side_from_0_00.txt) · [numbers](goalies/April_2026_right_side_from_0_00.json)

### April 2026, right side, from 0:31

![Sheet of the goalie April 2026, right side, from 0:31](goalies/April_2026_right_side_from_0_31.png)

More: [report](goalies/April_2026_right_side_from_0_31.txt) · [numbers](goalies/April_2026_right_side_from_0_31.json)

### April 2026, right side, from 1:04

![Sheet of the goalie April 2026, right side, from 1:04](goalies/April_2026_right_side_from_1_04.png)

More: [report](goalies/April_2026_right_side_from_1_04.txt) · [numbers](goalies/April_2026_right_side_from_1_04.json)

### April 2026, right side, from 1:24

![Sheet of the goalie April 2026, right side, from 1:24](goalies/April_2026_right_side_from_1_24.png)

More: [report](goalies/April_2026_right_side_from_1_24.txt) · [numbers](goalies/April_2026_right_side_from_1_24.json)

### April 2026, left side

![Sheet of the goalie April 2026, left side](goalies/April_2026_left_side.png)

More: [report](goalies/April_2026_left_side.txt) · [numbers](goalies/April_2026_left_side.json)

### Dec 2026, left side, checked shirt

![Sheet of the goalie Dec 2026, left side, checked shirt](goalies/Dec_2026_left_side_checked_shirt.png)

More: [report](goalies/Dec_2026_left_side_checked_shirt.txt) · [numbers](goalies/Dec_2026_left_side_checked_shirt.json)

### Dec 2026, right side, black wristband

![Sheet of the goalie Dec 2026, right side, black wristband](goalies/Dec_2026_right_side_black_wristband.png)

More: [report](goalies/Dec_2026_right_side_black_wristband.txt) · [numbers](goalies/Dec_2026_right_side_black_wristband.json)

### Dec 2026, right side, white T-shirt

![Sheet of the goalie Dec 2026, right side, white T-shirt](goalies/Dec_2026_right_side_white_T_shirt.png)

More: [report](goalies/Dec_2026_right_side_white_T_shirt.txt) · [numbers](goalies/Dec_2026_right_side_white_T_shirt.json)

### Dec 2026, left side, dark red shirt

![Sheet of the goalie Dec 2026, left side, dark red shirt](goalies/Dec_2026_left_side_dark_red_shirt.png)

More: [report](goalies/Dec_2026_left_side_dark_red_shirt.txt) · [numbers](goalies/Dec_2026_left_side_dark_red_shirt.json)

### Dec 2026, left side, green print

![Sheet of the goalie Dec 2026, left side, green print](goalies/Dec_2026_left_side_green_print.png)

More: [report](goalies/Dec_2026_left_side_green_print.txt) · [numbers](goalies/Dec_2026_left_side_green_print.json)

### Dec 2026, right side, from 0:00

![Sheet of the goalie Dec 2026, right side, from 0:00](goalies/Dec_2026_right_side_from_0_00.png)

More: [report](goalies/Dec_2026_right_side_from_0_00.txt) · [numbers](goalies/Dec_2026_right_side_from_0_00.json)

### Dec 2026, right side, from 0:15

![Sheet of the goalie Dec 2026, right side, from 0:15](goalies/Dec_2026_right_side_from_0_15.png)

More: [report](goalies/Dec_2026_right_side_from_0_15.txt) · [numbers](goalies/Dec_2026_right_side_from_0_15.json)

### Dec 2026, left side, from 0:15

![Sheet of the goalie Dec 2026, left side, from 0:15](goalies/Dec_2026_left_side_from_0_15.png)

More: [report](goalies/Dec_2026_left_side_from_0_15.txt) · [numbers](goalies/Dec_2026_left_side_from_0_15.json)

### Dec 2026, right side, from 0:49

![Sheet of the goalie Dec 2026, right side, from 0:49](goalies/Dec_2026_right_side_from_0_49.png)

More: [report](goalies/Dec_2026_right_side_from_0_49.txt) · [numbers](goalies/Dec_2026_right_side_from_0_49.json)

### Dec 2026, left side, from 0:49

![Sheet of the goalie Dec 2026, left side, from 0:49](goalies/Dec_2026_left_side_from_0_49.png)

More: [report](goalies/Dec_2026_left_side_from_0_49.txt) · [numbers](goalies/Dec_2026_left_side_from_0_49.json)

### Dec 2026, left side, from 1:06

![Sheet of the goalie Dec 2026, left side, from 1:06](goalies/Dec_2026_left_side_from_1_06.png)

More: [report](goalies/Dec_2026_left_side_from_1_06.txt) · [numbers](goalies/Dec_2026_left_side_from_1_06.json)

## All numbers

**Scores** (in brackets: where it could be with other possessions)

| Goalie | Goal coverage | Hard to read | Race | Total | Adaption (by luck) | Goals let in |
|---|--:|--:|--:|--:|--:|--:|
| April 2026, right side, from 1:24 | **47** (44-50) | **64** (58-71) | **74** (60-89) | **79** (76-82) | +0.1 (3.8) | 13 of 30 |
| 2025, right side, from 0:22 | **54** (51-56) | **68** (62-74) | **73** (63-83) | **70** (65-74) | −6.0 (4.6) | 3 of 15 |
| April 2026, right side, from 0:31 | **63** (59-67) | **69** (66-72) | **62** (55-69) | **70** (68-73) | −1.0 (2.5) | 10 of 24 |
| Dec 2026, right side, from 0:00 | **43** (36-51) | **62** (52-72) | **59** (43-76) | **65** (58-72) | +6.1 (9.7) | 3 of 8 |
| Dec 2026, left side, from 1:06 | **72** (59-85) | **61** (46-77) | **46** (30-61) | **62** (50-75) | +1.5 (6.1) | 4 of 13 |
| 2015 final, right side | **58** (54-63) | **59** (51-66) | **58** (48-68) | **60** (56-64) | −1.7 (2.6) | 10 of 23 |
| Dec 2026, left side, dark red shirt | **60** (55-64) | **61** (51-71) | **54** (45-64) | **58** (50-66) | −3.5 (4.7) | 16 of 38 |
| Dec 2026, right side, black wristband | **59** (53-65) | **55** (48-62) | **40** (36-43) | **53** (47-58) | −0.4 (3.7) | 23 of 50 |
| Dec 2026, right side, from 0:15 | **37** (27-47) | **50** (34-66) | **70** (59-81) | **53** (42-65) | - | 0 of 6 |
| 2025, left side, from 0:22 | **35** (28-41) | **59** (49-70) | **43** (30-56) | **51** (43-59) | −9.0 (5.8) | 10 of 18 |
| 2015 final, left side | **43** (37-49) | **58** (50-66) | **47** (38-56) | **48** (43-53) | −2.1 (2.8) | 16 of 34 |
| Dec 2026, right side, white T-shirt | **38** (37-40) | **55** (51-59) | **28** (19-37) | **48** (44-52) | +4.6 (6.5) | 12 of 24 |
| Dec 2026, left side, green print | **60** (56-64) | **45** (38-51) | **44** (31-57) | **46** (41-51) | −0.5 (3.3) | 21 of 38 |
| Dec 2026, left side, from 0:49 | **16** (11-21) | **52** (39-65) | **54** (36-73) | **45** (37-53) | +10.3 (19.8) | 0 of 9 |
| Dec 2026, left side, checked shirt | **58** (54-63) | **42** (39-45) | **53** (36-69) | **44** (42-47) | +4.6 (4.4) | 17 of 37 |
| 2019, left side | **71** (60-83) | **38** (26-51) | **42** (30-54) | **42** (31-54) | 0.0 (5.9) | 9 of 23 |
| April 2026, right side, from 0:00 | **56** (49-62) | **35** (26-43) | **31** (19-43) | **37** (30-45) | −0.4 (3.5) | 11 of 20 |
| April 2026, left side | **36** (31-40) | **36** (34-39) | **47** (41-53) | **36** (34-39) | −2.0 (5.3) | 24 of 52 |
| Dec 2026, right side, from 0:49 | **38** (34-42) | **38** (26-50) | **30** (19-41) | **35** (26-45) | +3.1 (8.0) | 1 of 11 |
| Dec 2026, left side, from 0:15 | **52** (41-64) | **20** (10-30) | - | **23** (17-30) | +8.9 (6.0) | 4 of 9 |
| April 2026, right side, from 1:04 | **40** (37-44) | **20** (16-23) | **38** (29-47) | **22** (19-25) | +2.5 (6.1) | 8 of 34 |

**How often is each spot open?**

| Goalie | 5 far post | 4 far half | 3 centre | 2 near half | 1 near post | Possessions | Seconds |
|---|--:|--:|--:|--:|--:|--:|--:|
| 2015 final, right side | **68%** | 52% | 36% | 29% | 59% | 31 | 344 |
| 2015 final, left side | 53% | **59%** | 43% | 56% | 58% | 39 | 395 |
| 2019, left side | 51% | 37% | 32% | 35% | **72%** | 32 | 267 |
| 2025, right side, from 0:22 | 54% | 36% | 47% | 46% | **70%** | 20 | 83 |
| 2025, left side, from 0:22 | 67% | 50% | 39% | 48% | **68%** | 26 | 96 |
| April 2026, right side, from 0:00 | **81%** | 39% | 41% | 30% | 50% | 22 | 167 |
| April 2026, right side, from 0:31 | **67%** | 48% | 44% | 37% | 42% | 31 | 330 |
| April 2026, right side, from 1:04 | 74% | 39% | 21% | 38% | **85%** | 49 | 184 |
| April 2026, right side, from 1:24 | **95%** | 81% | 17% | 39% | 16% | 39 | 393 |
| April 2026, left side | 74% | 49% | 30% | 36% | **75%** | 103 | 633 |
| Dec 2026, left side, checked shirt | 62% | 40% | 36% | 39% | **66%** | 49 | 255 |
| Dec 2026, right side, black wristband | 59% | 47% | 37% | 44% | **59%** | 72 | 550 |
| Dec 2026, right side, white T-shirt | **72%** | 55% | 43% | 42% | 54% | 35 | 220 |
| Dec 2026, left side, dark red shirt | 54% | 45% | 33% | 49% | **64%** | 46 | 246 |
| Dec 2026, left side, green print | **69%** | 39% | 42% | 32% | 59% | 40 | 426 |
| Dec 2026, right side, from 0:00 | **87%** | 57% | 35% | 35% | 41% | 14 | 58 |
| Dec 2026, right side, from 0:15 | 62% | 47% | 43% | 54% | **66%** | 18 | 113 |
| Dec 2026, left side, from 0:15 | 65% | 30% | 39% | 24% | **90%** | 13 | 73 |
| Dec 2026, right side, from 0:49 | **84%** | 48% | 35% | 23% | 69% | 14 | 59 |
| Dec 2026, left side, from 0:49 | 57% | 60% | 57% | **63%** | 63% | 15 | 88 |
| Dec 2026, left side, from 1:06 | 41% | 52% | 53% | 32% | **55%** | 16 | 63 |

**How easy to read?** Open goal for a shooter who ...

| Goalie | shoots anywhere | weakest spot | widest hole | knows the habits | and waits |
|---|--:|--:|--:|--:|--:|
| 2015 final, right side | 45% | 48% | 56% | 56% | 66% |
| 2015 final, left side | 54% | 55% | 68% | 69% | 80% |
| 2019, left side | 45% | 73% | 66% | 77% | 83% |
| 2025, right side, from 0:22 | 43% | 53% | 43% | 54% | 63% |
| 2025, left side, from 0:22 | 53% | 69% | 65% | 70% | 80% |
| April 2026, right side, from 0:00 | 48% | 80% | 69% | 78% | 83% |
| April 2026, right side, from 0:31 | 43% | 46% | 48% | 55% | 63% |
| April 2026, right side, from 1:04 | 50% | 84% | 86% | 90% | 92% |
| April 2026, right side, from 1:24 | 34% | 43% | 39% | 49% | 68% |
| April 2026, left side | 50% | 72% | 78% | 78% | 85% |
| Dec 2026, left side, checked shirt | 47% | 60% | 63% | 73% | 77% |
| Dec 2026, right side, black wristband | 48% | 61% | 60% | 67% | 75% |
| Dec 2026, right side, white T-shirt | 52% | 69% | 67% | 69% | 76% |
| Dec 2026, left side, dark red shirt | 48% | 57% | 61% | 62% | 69% |
| Dec 2026, left side, green print | 47% | 69% | 68% | 72% | 81% |
| Dec 2026, right side, from 0:00 | 44% | 55% | 57% | 57% | 63% |
| Dec 2026, right side, from 0:15 | 44% | 61% | 66% | 63% | 77% |
| Dec 2026, left side, from 0:15 | 48% | 92% | 86% | 89% | 95% |
| Dec 2026, right side, from 0:49 | 51% | 84% | 77% | 82% | 85% |
| Dec 2026, left side, from 0:49 | 53% | 52% | 72% | 75% | 91% |
| Dec 2026, left side, from 1:06 | 46% | 41% | 52% | 59% | 56% |

**How does the goalie move?**

| Goalie | Goalkeeper stands still | 2-rod stands still | Changes in 10 s | Side by side | Hole between | Behind each other |
|---|--:|--:|--:|--:|--:|--:|
| 2015 final, right side | 48% | 43% | 1.5 | 67% | 29% | 5% |
| 2015 final, left side | 58% | 36% | 7.7 | 51% | 37% | 12% |
| 2019, left side | 50% | 46% | 2.7 | 62% | 36% | 1% |
| 2025, right side, from 0:22 | 32% | 36% | 1.4 | 46% | 43% | 11% |
| 2025, left side, from 0:22 | 53% | 38% | 4.3 | 59% | 29% | 12% |
| April 2026, right side, from 0:00 | 49% | 52% | 5.7 | 53% | 42% | 5% |
| April 2026, right side, from 0:31 | 54% | 51% | 5.5 | 59% | 34% | 6% |
| April 2026, right side, from 1:04 | 65% | 58% | 0.3 | 75% | 10% | 15% |
| April 2026, right side, from 1:24 | 77% | 58% | 1.4 | 80% | 19% | 1% |
| April 2026, left side | 49% | 44% | 0.7 | 74% | 13% | 13% |
| Dec 2026, left side, checked shirt | 55% | 42% | 3.6 | 68% | 28% | 4% |
| Dec 2026, right side, black wristband | 60% | 49% | 5.6 | 60% | 31% | 8% |
| Dec 2026, right side, white T-shirt | 44% | 35% | 5.9 | 58% | 28% | 14% |
| Dec 2026, left side, dark red shirt | 63% | 56% | 1.1 | 70% | 28% | 2% |
| Dec 2026, left side, green print | 58% | 54% | 3.3 | 52% | 45% | 3% |
| Dec 2026, right side, from 0:00 | 53% | 44% | 2.8 | 67% | 29% | 4% |
| Dec 2026, right side, from 0:15 | 82% | 69% | 1.7 | 73% | 24% | 2% |
| Dec 2026, left side, from 0:15 | 74% | 65% | 0.7 | 56% | 40% | 4% |
| Dec 2026, right side, from 0:49 | 61% | 40% | 2.5 | 59% | 28% | 13% |
| Dec 2026, left side, from 0:49 | 64% | 55% | 2.0 | 51% | 19% | 30% |
| Dec 2026, left side, from 1:06 | 69% | 63% | 5.3 | 42% | 50% | 8% |

**The race**

| Goalie | Shots with a run-up | Goes with the shot | By chance | Towards the shot after 0.27 s | Starts after |
|---|--:|--:|--:|--:|--:|
| 2015 final, right side | 27 | 67% | 30% | 26 mm | 0.15 s |
| 2015 final, left side | 34 | 32% | 38% | 13 mm | no clear race |
| 2019, left side | 18 | 28% | 34% | 5 mm | no clear race |
| 2025, right side, from 0:22 | 15 | 80% | 31% | 44 mm | 0.15 s |
| 2025, left side, from 0:22 | 9 | 56% | 34% | 6 mm | no clear race |
| April 2026, right side, from 0:00 | 11 | 45% | 29% | −8 mm | no clear race |
| April 2026, right side, from 0:31 | 18 | 72% | 31% | 29 mm | 0.11 s |
| April 2026, right side, from 1:04 | 38 | 34% | 22% | 2 mm | no clear race |
| April 2026, right side, from 1:24 | 23 | 78% | 13% | 54 mm | 0.16 s |
| April 2026, left side | 55 | 47% | 25% | 13 mm | 0.16 s |
| Dec 2026, left side, checked shirt | 29 | 48% | 29% | 21 mm | 0.12 s |
| Dec 2026, right side, black wristband | 57 | 39% | 29% | 5 mm | no clear race |
| Dec 2026, right side, white T-shirt | 21 | 33% | 39% | −9 mm | no clear race |
| Dec 2026, left side, dark red shirt | 36 | 58% | 28% | 21 mm | 0.20 s |
| Dec 2026, left side, green print | 37 | 30% | 23% | 8 mm | no clear race |
| Dec 2026, right side, from 0:00 | 11 | 73% | 19% | 33 mm | 0.16 s |
| Dec 2026, right side, from 0:15 | 11 | 82% | 20% | 41 mm | 0.17 s |
| Dec 2026, left side, from 0:15 | 6 | - | - | - | no clear race |
| Dec 2026, right side, from 0:49 | 10 | 20% | 35% | −9 mm | no clear race |
| Dec 2026, left side, from 0:49 | 8 | 50% | 25% | 26 mm | 0.19 s |
| Dec 2026, left side, from 1:06 | 7 | 29% | 29% | 9 mm | no clear race |

## Limits

- 86% of 198 goals went through a line measured as open (same lines at other moments 67%). The moment of the hit is the weak point.
- Balls that only got away from the rod are not counted as shots (about 70 of 635).
- Shots within 1 s after a change of man: 52% goals against 41%. Compared goalie by goalie only 4 points more, so it can be luck.
- Straight shots only, no banks or sharp angles.
- The shooter starts 0.3 s after seeing a hole (Aslak's estimate, the ball is often being rocked). `SEE` in `foos/goalie.py`.
- The goalkeeper hidden behind the near goal is followed by the rubber stop on the rod (within about 4 mm). Not possible in the 2019 video.
- Live needs 12 possessions of the same goalie. New sheet at a new match, when all have left, or key `g`. Not tried with a real camera.
- Three of 20 goalies stand out in adaption: one closes the spot more, two less. With so many goalies that can be luck too.

## Next ideas

- Wanted by Aslak, further down in development: find the start times (race of the goalie, shooter) for each game instead of one general goalie model. A very clear racer needs about 8 shots with a run-up, others more than 25. One game is usually too short, so begin with the earlier games of the same goalie and adjust during the game. 60 pictures per second would help.
- Aslak checks a few reports of goalies he knows.
- Adaption: record one pair of players for many games, then look again.
