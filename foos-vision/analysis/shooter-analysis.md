# Shooter analysis (27 December 2026)

Asked for by Aslak: first an open look at the shooters without his ideas in mind, then compare with his three points: how well the shooter reads the hole, how well the shooter reads that the goalie adapts, and where shots go and why they fail.

**Contents**: [In short](#in-short) · [Shots and why they failed](#shots-and-why-they-failed) · [Reading the hole](#reading-the-hole) · [Reading that the goalie adapts](#reading-that-the-goalie-adapts) · [Habits of the shooters](#habits-of-the-shooters) · [Every shooter](#every-shooter) · [All numbers](#all-numbers) · [Limits](#limits)

The other side of the same possessions: [goalie-analysis.md](goalie-analysis.md). Page to play with: "Reading the goalie", https://claude.ai/artifact/MAWqQerznAfRahZECnxBkZ

## In short

| What | Result |
|---|---|
| Material | 562 shots from the 3-rod by 24 players, 247 goals (44%) |
| Why shots were stopped | 36% already closed at the decision, 35% closed just before the hit, 29% the goalie got there |
| Reading the hole | weak: 2 of 24 possible points |
| Good chances | one in 498 of 523 waits, taken in 63 |
| Reading that the goalie adapts | not seen, the goalies hardly adapted |
| Clearest habit | the waiting time before the shot, 3.7 to 11 s |

Who shoots was judged by Claude from clothes and hands, **not checked by Aslak**. Part of the shots of the April 2026 shooter with the white glove on the left side is practice.

## Shots and why they failed

![Where the shots went, and why they failed](pictures/s_map.png)

| Spot | Shots | Goals | Already closed at the decision | Closed just before the hit | The goalie got there | Beside the goal | Cannot be told |
|---|--:|--:|--:|--:|--:|--:|--:|
| 5 far post | 152 | 74 (49%) | 13 | 19 | 21 | 7 | 18 |
| 4 far half | 103 | 35 (34%) | 21 | 17 | 17 | 0 | 13 |
| 3 centre | 93 | 47 (51%) | 13 | 14 | 14 | 0 | 5 |
| 2 near half | 119 | 49 (41%) | 30 | 23 | 11 | 0 | 6 |
| 1 near post | 95 | 42 (44%) | 10 | 11 | 7 | 8 | 17 |
| **All** | 562 | 247 (44%) | 87 | 84 | 70 | 15 | 59 |

The differences between the spots can be luck.

![Who stopped the ball and when the way was closed](pictures/s_stops.png)

## Reading the hole

![Reading the hole: 2 of 24 possible points](pictures/s_read.png)

The small gain comes from liking spots that are often open. Picking the right moment adds almost nothing.

![Good chances go by](pictures/s_chances.png)

A good chance is a spot that is open 3 times out of 4 when it looks like that. There was one for 3.1 of the 7.3 seconds before a shot.

![Scores of 15 shooters](pictures/s_scores.png)

The score "reads the goalie" differs somewhat between players (0.4 between two halves of the shots, 1 = the same), so it needs many shots. The quick run-up is more stable (0.7).

## Reading that the goalie adapts

Not seen. The goalies did not adapt clearly (see `goalie-analysis.md`), so there was little to read. Shooters did not go to spots that had just opened up (0.1 points, luck gives up to 0.8). They did not get clearly better against the same goalie either:

![Goals in the first and second half of the shots at the same goalie](pictures/s_halves.png)

## Habits of the shooters

This is the open look, made before comparing with Aslak's points.

![Waiting time of every shooter](pictures/s_wait.png)

The waiting time is the clearest habit of all: nearly the same in two halves of the shots (0.9). A goalie can learn it.

![Seconds with the ball for all shots](pictures/s_hist.png)

![Where the ball waits before the run-up](pictures/s_start.png)

![Share of the shots at each spot for every shooter](pictures/s_spots.png)

The spot is well mixed: only 3 of 15 shooters have a favourite that is more than luck, and it cannot be forecast before the run starts. They tend to avoid the same spot twice in a row (19% against 22% by chance), which is not proven.

![What made no clear difference](pictures/s_nodiff.png)

## Every shooter

[2015 final, left side](#2015-final-left-side) · [2015 final, right side](#2015-final-right-side) · [2019, right side](#2019-right-side) · [2025, right side, white glove](#2025-right-side-white-glove) · [2025, left side, from 0:22](#2025-left-side-from-022) · [April 2026, left side, white glove](#april-2026-left-side-white-glove) · [April 2026, left side, black and white print](#april-2026-left-side-black-and-white-print) · [April 2026, left side, dark hoodie](#april-2026-left-side-dark-hoodie) · [April 2026, right side, white glove](#april-2026-right-side-white-glove) · [April 2026, right side, white T-shirt](#april-2026-right-side-white-t-shirt) · [Dec 2026, left side, jeans shirt](#dec-2026-left-side-jeans-shirt) · [Dec 2026, left side, olive T-shirt](#dec-2026-left-side-olive-t-shirt) · [Dec 2026, black T-shirt and white glove](#dec-2026-black-t-shirt-and-white-glove) · [Dec 2026, right side, sun print](#dec-2026-right-side-sun-print) · [Dec 2026, white T-shirt](#dec-2026-white-t-shirt)

### 2015 final, left side

![Sheet of the shooter 2015 final, left side](shooters/2015_final_left_side.png)

More: [report](shooters/2015_final_left_side.txt) · [numbers](shooters/2015_final_left_side.json)

### 2015 final, right side

![Sheet of the shooter 2015 final, right side](shooters/2015_final_right_side.png)

More: [report](shooters/2015_final_right_side.txt) · [numbers](shooters/2015_final_right_side.json)

### 2019, right side

![Sheet of the shooter 2019, right side](shooters/2019_right_side.png)

More: [report](shooters/2019_right_side.txt) · [numbers](shooters/2019_right_side.json)

### 2025, right side, white glove

![Sheet of the shooter 2025, right side, white glove](shooters/2025_right_side_white_glove.png)

More: [report](shooters/2025_right_side_white_glove.txt) · [numbers](shooters/2025_right_side_white_glove.json)

### 2025, left side, from 0:22

![Sheet of the shooter 2025, left side, from 0:22](shooters/2025_left_side_from_0_22.png)

More: [report](shooters/2025_left_side_from_0_22.txt) · [numbers](shooters/2025_left_side_from_0_22.json)

### April 2026, left side, white glove

![Sheet of the shooter April 2026, left side, white glove](shooters/April_2026_left_side_white_glove.png)

More: [report](shooters/April_2026_left_side_white_glove.txt) · [numbers](shooters/April_2026_left_side_white_glove.json)

### April 2026, left side, black and white print

![Sheet of the shooter April 2026, left side, black and white print](shooters/April_2026_left_side_black_and_white_print.png)

More: [report](shooters/April_2026_left_side_black_and_white_print.txt) · [numbers](shooters/April_2026_left_side_black_and_white_print.json)

### April 2026, left side, dark hoodie

![Sheet of the shooter April 2026, left side, dark hoodie](shooters/April_2026_left_side_dark_hoodie.png)

More: [report](shooters/April_2026_left_side_dark_hoodie.txt) · [numbers](shooters/April_2026_left_side_dark_hoodie.json)

### April 2026, right side, white glove

![Sheet of the shooter April 2026, right side, white glove](shooters/April_2026_right_side_white_glove.png)

More: [report](shooters/April_2026_right_side_white_glove.txt) · [numbers](shooters/April_2026_right_side_white_glove.json)

### April 2026, right side, white T-shirt

![Sheet of the shooter April 2026, right side, white T-shirt](shooters/April_2026_right_side_white_T_shirt.png)

More: [report](shooters/April_2026_right_side_white_T_shirt.txt) · [numbers](shooters/April_2026_right_side_white_T_shirt.json)

### Dec 2026, left side, jeans shirt

![Sheet of the shooter Dec 2026, left side, jeans shirt](shooters/Dec_2026_left_side_jeans_shirt.png)

More: [report](shooters/Dec_2026_left_side_jeans_shirt.txt) · [numbers](shooters/Dec_2026_left_side_jeans_shirt.json)

### Dec 2026, left side, olive T-shirt

![Sheet of the shooter Dec 2026, left side, olive T-shirt](shooters/Dec_2026_left_side_olive_T_shirt.png)

More: [report](shooters/Dec_2026_left_side_olive_T_shirt.txt) · [numbers](shooters/Dec_2026_left_side_olive_T_shirt.json)

### Dec 2026, black T-shirt and white glove

![Sheet of the shooter Dec 2026, black T-shirt and white glove](shooters/Dec_2026_black_T_shirt_and_white_glove.png)

More: [report](shooters/Dec_2026_black_T_shirt_and_white_glove.txt) · [numbers](shooters/Dec_2026_black_T_shirt_and_white_glove.json)

### Dec 2026, right side, sun print

![Sheet of the shooter Dec 2026, right side, sun print](shooters/Dec_2026_right_side_sun_print.png)

More: [report](shooters/Dec_2026_right_side_sun_print.txt) · [numbers](shooters/Dec_2026_right_side_sun_print.json)

### Dec 2026, white T-shirt

![Sheet of the shooter Dec 2026, white T-shirt](shooters/Dec_2026_white_T_shirt.png)

More: [report](shooters/Dec_2026_white_T_shirt.txt) · [numbers](shooters/Dec_2026_white_T_shirt.json)

## All numbers

Every single shot is in [shots.csv](shooters/shots.csv): time in the video, spot, goal or why not, and the best spot at that moment.

**Scores and shots**

| Shooter | Reads the goalie | Quick run-up | Shots | Goals | Took the best spot | Took a good chance |
|---|--:|--:|--:|--:|--:|--:|
| April 2026, right side, white T-shirt | **67** (49-85) | **50** (38-62) | 20 | 8 (40%) | 8 of 18 | 6 of 18 |
| Dec 2026, left side, jeans shirt | **64** (49-79) | **39** (26-53) | 25 | 11 (44%) | 8 of 25 | 6 of 25 |
| 2025, left side, from 0:22 | **57** (46-67) | **42** (25-58) | 17 | 4 (24%) | 5 of 15 | 0 of 14 |
| April 2026, right side, white glove | **56** (36-77) | **32** (18-47) | 14 | 4 (29%) | 5 of 13 | 6 of 13 |
| April 2026, left side, dark hoodie | **54** (35-73) | **42** (30-53) | 20 | 11 (55%) | 7 of 20 | 6 of 20 |
| April 2026, left side, white glove | **51** (34-67) | **36** (26-47) | 34 | 8 (24%) | 6 of 34 | 8 of 34 |
| Dec 2026, white T-shirt | **51** (38-63) | **73** (69-76) | 57 | 31 (54%) | 14 of 47 | 5 of 47 |
| Dec 2026, left side, olive T-shirt | **50** (36-63) | **48** (39-58) | 35 | 17 (49%) | 10 of 35 | 1 of 33 |
| 2015 final, left side | **48** (38-57) | **68** (60-76) | 23 | 10 (43%) | 6 of 23 | 0 of 23 |
| 2019, right side | **48** (31-66) | **75** (69-81) | 23 | 9 (39%) | 3 of 23 | 3 of 23 |
| April 2026, left side, black and white print | **48** (40-57) | **51** (44-57) | 54 | 23 (43%) | 15 of 54 | 0 of 54 |
| 2015 final, right side | **41** (32-50) | **69** (64-75) | 34 | 16 (47%) | 5 of 34 | 1 of 34 |
| Dec 2026, black T-shirt and white glove | **32** (19-45) | **57** (47-68) | 35 | 14 (40%) | 7 of 35 | 0 of 33 |
| Dec 2026, right side, sun print | **30** (21-39) | **45** (37-53) | 59 | 25 (42%) | 5 of 58 | 1 of 58 |
| 2025, right side, white glove | **24** (10-37) | **43** (30-56) | 33 | 20 (61%) | 1 of 32 | 1 of 28 |

**Goals of shots at each spot**

| Shooter | 5 far post | 4 far half | 3 centre | 2 near half | 1 near post | Favourite |
|---|--:|--:|--:|--:|--:|--:|
| 2015 final, left side | 3 of 5 | 2 of 8 | 0 of 2 | 3 of 5 | 2 of 3 | 4 (can be luck) |
| 2015 final, right side | 2 of 9 | 3 of 5 | 3 of 8 | 4 of 7 | 4 of 5 | 5 (can be luck) |
| 2019, right side | 3 of 7 | 1 of 3 | 3 of 4 | 1 of 7 | 1 of 2 | 2 (can be luck) |
| 2025, right side, white glove | 4 of 7 | 1 of 5 | 7 of 9 | 7 of 11 | 1 of 1 | 2 (can be luck) |
| 2025, left side, from 0:22 | 3 of 8 | 0 of 0 | 1 of 4 | 0 of 4 | 0 of 1 | 5 (can be luck) |
| April 2026, left side, white glove | 2 of 10 | 0 of 3 | 1 of 5 | 4 of 11 | 1 of 5 | 2 (can be luck) |
| April 2026, left side, black and white print | 5 of 11 | 9 of 22 | 3 of 6 | 4 of 7 | 2 of 8 | 4 |
| April 2026, left side, dark hoodie | 5 of 7 | 1 of 3 | 1 of 1 | 2 of 5 | 2 of 4 | 5 (can be luck) |
| April 2026, right side, white glove | 0 of 2 | 1 of 2 | 0 of 1 | 0 of 2 | 3 of 7 | 1 (can be luck) |
| April 2026, right side, white T-shirt | 2 of 7 | 0 of 1 | 1 of 1 | 0 of 3 | 5 of 8 | 1 (can be luck) |
| Dec 2026, left side, jeans shirt | 5 of 10 | 3 of 5 | 1 of 3 | 0 of 1 | 2 of 6 | 5 (can be luck) |
| Dec 2026, left side, olive T-shirt | 4 of 12 | 3 of 5 | 3 of 4 | 6 of 9 | 1 of 5 | 5 (can be luck) |
| Dec 2026, black T-shirt and white glove | 3 of 11 | 0 of 0 | 2 of 5 | 4 of 12 | 5 of 7 | 2 (can be luck) |
| Dec 2026, right side, sun print | 7 of 9 | 3 of 9 | 10 of 22 | 3 of 15 | 2 of 4 | 3 |
| Dec 2026, white T-shirt | 17 of 22 | 4 of 18 | 5 of 9 | 3 of 5 | 2 of 3 | 5 |

**Why the shots failed**

| Shooter | Already closed | Closed just before the hit | The goalie got there | Beside | Cannot be told | By the 2-rod | By the goalkeeper |
|---|--:|--:|--:|--:|--:|--:|--:|
| 2015 final, left side | 4 | 6 | 1 | 0 | 2 | 3 | 8 |
| 2015 final, right side | 2 | 7 | 2 | 1 | 6 | 4 | 7 |
| 2019, right side | 7 | 4 | 0 | 1 | 2 | 8 | 3 |
| 2025, right side, white glove | 2 | 6 | 5 | 0 | 0 | 4 | 9 |
| 2025, left side, from 0:22 | 3 | 2 | 3 | 1 | 4 | 3 | 5 |
| April 2026, left side, white glove | 8 | 6 | 5 | 0 | 7 | 8 | 11 |
| April 2026, left side, black and white print | 7 | 6 | 12 | 2 | 4 | 9 | 16 |
| April 2026, left side, dark hoodie | 3 | 3 | 1 | 2 | 0 | 4 | 3 |
| April 2026, right side, white glove | 5 | 2 | 3 | 0 | 0 | 3 | 7 |
| April 2026, right side, white T-shirt | 2 | 2 | 1 | 0 | 7 | 2 | 3 |
| Dec 2026, left side, jeans shirt | 6 | 0 | 5 | 0 | 3 | 4 | 7 |
| Dec 2026, left side, olive T-shirt | 7 | 7 | 1 | 1 | 2 | 8 | 7 |
| Dec 2026, black T-shirt and white glove | 7 | 4 | 7 | 0 | 3 | 9 | 9 |
| Dec 2026, right side, sun print | 6 | 14 | 9 | 0 | 5 | 13 | 16 |
| Dec 2026, white T-shirt | 12 | 11 | 3 | 0 | 0 | 11 | 15 |

**Reading the goalie, in points more open than shooting anywhere**

| Shooter | All | From the spot | From the moment | Possible | First half | Second half | Good chance, seconds |
|---|--:|--:|--:|--:|--:|--:|--:|
| 2015 final, left side | +2.1 | +1.1 | +1.0 | +12 | +4.9 | −1.1 | 1.1 of 11.7 |
| 2015 final, right side | −0.2 | −1.1 | +0.9 | +13 | −0.2 | −0.2 | 4.5 of 10.0 |
| 2019, right side | +2.1 | −2.8 | +4.8 | +33 | +1.5 | +2.2 | 5.5 of 9.9 |
| 2025, right side, white glove | −8.3 | −4.1 | −4.2 | +24 | −16.0 | −4.5 | 2.1 of 3.5 |
| 2025, left side, from 0:22 | +5.6 | +5.2 | +0.4 | +13 | +1.8 | +9.2 | 0.1 of 4.5 |
| April 2026, left side, white glove | +3.3 | +1.6 | +1.8 | +39 | +4.0 | +2.6 | 3.3 of 3.4 |
| April 2026, left side, black and white print | +2.4 | +2.1 | +0.4 | +15 | +5.2 | −0.3 | 0.4 of 10.5 |
| April 2026, left side, dark hoodie | +5.9 | +5.6 | +0.4 | +34 | +7.3 | +4.5 | 5.5 of 7.3 |
| April 2026, right side, white glove | +9.9 | +8.7 | +1.2 | +32 | +9.5 | +6.1 | 4.5 of 5.7 |
| April 2026, right side, white T-shirt | +14.5 | +13.3 | +1.2 | +30 | +14.6 | +14.3 | 6.5 of 8.3 |
| Dec 2026, left side, jeans shirt | +9.6 | +5.4 | +4.2 | +26 | +4.7 | +14.5 | 2.6 of 5.1 |
| Dec 2026, left side, olive T-shirt | +2.9 | +1.9 | +0.9 | +21 | +3.4 | +1.3 | 2.6 of 8.8 |
| Dec 2026, black T-shirt and white glove | −4.7 | −0.9 | −3.8 | +21 | −4.5 | −5.2 | 3.0 of 7.2 |
| Dec 2026, right side, sun print | −4.1 | −3.7 | −0.3 | +22 | −2.6 | −4.7 | 1.3 of 4.7 |
| Dec 2026, white T-shirt | +3.4 | +2.0 | +1.4 | +26 | +6.6 | −0.4 | 5.4 of 10.6 |

**Time and run-up**

| Shooter | Shoots after | Half of the shots | 8 of 10 shots | After 13 s | Run-up | Ball waits, from the centre |
|---|--:|--:|--:|--:|--:|--:|
| 2015 final, left side | 9.8 s | 8.2-14.7 s | 7.2-16.0 s | 35% | 0.13 s | 27 mm near |
| 2015 final, right side | 9.3 s | 7.9-10.8 s | 6.9-13.2 s | 15% | 0.13 s | 4 mm far |
| 2019, right side | 9.8 s | 6.2-10.3 s | 5.5-11.1 s | 4% | 0.12 s | 11 mm far |
| 2025, right side, white glove | 3.7 s | 2.0-4.9 s | 1.0-5.8 s | 0% | 0.21 s | 12 mm far |
| 2025, left side, from 0:22 | 5.2 s | 3.7-6.1 s | 2.9-6.9 s | 0% | 0.23 s | 69 mm far |
| April 2026, left side, white glove | 3.8 s | 2.8-4.9 s | 2.3-5.5 s | 0% | 0.23 s | 4 mm far |
| April 2026, left side, black and white print | 10.8 s | 8.3-13.1 s | 6.9-15.2 s | 28% | 0.19 s | 74 mm near |
| April 2026, left side, dark hoodie | 8.1 s | 7.1-9.4 s | 5.5-10.5 s | 0% | 0.22 s | 75 mm near |
| April 2026, right side, white glove | 5.7 s | 4.8-9.0 s | 3.7-10.7 s | 7% | 0.26 s | 8 mm far |
| April 2026, right side, white T-shirt | 8.7 s | 6.9-10.2 s | 2.7-12.5 s | 10% | 0.19 s | 13 mm near |
| Dec 2026, left side, jeans shirt | 5.6 s | 4.1-6.9 s | 2.9-8.4 s | 0% | 0.23 s | 69 mm near |
| Dec 2026, left side, olive T-shirt | 9.7 s | 6.7-11.3 s | 3.4-12.9 s | 9% | 0.19 s | 5 mm far |
| Dec 2026, black T-shirt and white glove | 6.6 s | 4.6-9.1 s | 1.9-11.8 s | 9% | 0.16 s | 77 mm far |
| Dec 2026, right side, sun print | 5.6 s | 2.4-6.4 s | 1.8-8.1 s | 3% | 0.20 s | 68 mm far |
| Dec 2026, white T-shirt | 11.0 s | 7.3-13.7 s | 6.2-16.0 s | 32% | 0.13 s | 66 mm near |

## Limits

- The reason of one single shot is often wrong. A figure was within 3 cm of the ball in 73% of the stopped shots, luck would give 54%. Use the totals.
- The spot of a stopped shot is known to about 1.5 cm, so neighbouring spots mix.
- Balls that only got away from the rod are not counted (about 70). With them it was 635 shots and 39% goals.
- Grips and hit types were left out: they are often unknown for stopped shots, so goals look too good for the known ones.

## Next ideas

- Aslak checks some shots in `shots.csv` (time in the video, reason).
- Try the forecast with a shooter who follows it.
- Start times of shooter and goalie for each game (wanted by Aslak later).
