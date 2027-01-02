# 5-rod analysis (28 December 2026)

Asked for by Aslak: the same evaluator as for the goalie, now for the 5-rod, both defence and offence. The offence mostly passes and sometimes shoots at goal.

**Contents**: [In short](#in-short) · [Three ways](#three-ways-past-the-other-5-rod) · [Defence](#defence-where-is-it-open) · [Scores](#scores-for-the-defence) · [Offence](#offence-where-do-the-passes-go) · [Reading the hole](#does-the-passer-read-the-hole) · [Does the pass give itself away?](#does-the-pass-give-itself-away) · [Shots](#shots-at-goal-from-the-5-rod) · [What to train](#what-to-train) · [Fair test](#fair-test-on-new-videos) · [Every player](#every-player) · [All numbers](#all-numbers) · [Limits](#limits)

The others: [goalie-analysis.md](goalie-analysis.md), [shooter-analysis.md](shooter-analysis.md), [rod-value.md](rod-value.md). Page to play with: "Reading the 5-rod", https://claude.ai/artifact/PwLh7oQP4KkpQHN5RUuK7U

## In short

| What | Result |
|---|---|
| Material | 972 times that a 5-rod had the ball, in five videos: 671 passes and 65 shots at goal. 21 defenders and 18 passers with enough material |
| What becomes of a pass | 47% caught, 37% stopped by the other 5-rod, 16% get past it but are not caught |
| Wall or lane? | 39% wall, 44% lane, 9% further in, 7% in the middle. Caught equally often: 49%, 48% and 49%; in the middle only 26% |
| The defender | can never close the wall and the lane at the same time. One of them is always open |
| Knowing the habits of the defender | should help on paper (72% open ways instead of 60%), but did not in the real passes (43% caught against 51%) |
| The hole you see when you decide | is worth nothing. Caught: 49% when it was open, 47% when it was closed |
| The hole at the moment of the hit | counts: 56% against 38% |
| Can the defender see which way it goes? | no. Until 0.15 s before the hit it is a coin toss |
| Race and adaption | not seen |
| Shots at goal | 13 of 65 went in. One shot is worth about as much as one pass |
| Who is the best passer or defender? | cannot be told yet. The differences are not bigger than luck |

So the 5-rod is a different game from the goal. There the habits of a goalie can be read and used. Here both sides guess: everything changes in about 0.2 s, and a pass needs 0.7 s from the decision until it is past the other 5-rod.

Who plays was judged by Claude from sleeves and gloves, **not checked by Aslak**. In doubles the player with the 3-rod also has the 5-rod, so the names are those of the shooters.

## Three ways past the other 5-rod

Everything is seen by the player with the ball, from the side wall that is nearest to the ball.

![The four places of the outer man](pictures/f_ways.png)

- **Wall**: a wall pass. It meets the other 5-rod about 4 cm from the side wall.
- **Lane**: a lane pass, about 11 cm from the wall. Most shots at goal from the 5-rod go through here too.
- **Inside**: a lane pass further in, about 19 cm from the wall.

The best place to stand closes 52% of the ways, counted by how often they are used. No player gets near that all the time.

**Does the measuring work?** Yes. When the pictures say that a foot was in the way, the ball was stopped.

![Stopped passes by distance to the foot](pictures/f_room.png)

## Defence: where is it open?

![How often each way is open, by seconds](pictures/f_open.png)

In the first 2 seconds the lane is open 6 points more often than later (18 of 22 players), and the wall 4 points less often. Few use it: only 53 of 561 wall and lane passes came that early.

![Where the outer man stands](pictures/f_stand.png)

Every defender has a favourite place. On the measured holds, always playing the other way finds it open 72% of the time instead of 60%, and more detailed signs add almost nothing.

**But in the real passes this did not help**: 43% were caught through the way that this defender usually leaves open, and 51% through the others. That difference can be luck. It may also be that he comes back to the open way once the ball is in front of it.

![Open way for five kinds of passers](pictures/f_habits.png)

On average the outer man is far from the wall for 15% of the time. There he closes nothing.

## Scores for the defence

The same scores as for the goalies: 0 to 100, 50 is the average of the 21 defenders, 15 points are one step by which players really differ.

![Scores of all defenders](pictures/f_scores.png)

| Score | What it counts | Same player in two halves (1 = the same) |
|---|---|---|
| Coverage | How much of the ways is closed while the passer waits. Ways count by how often they are used: wall 42, lane 48, inside 10% | 0.56 |
| Hard to read | How little it helps a passer to know the habits | 0.06: **not a steady property yet** |
| Total | How often the ways are closed for a passer who knows this player | 0.26 |
| Race | Does the rod go with the ball when its last run begins? In mm after 0.27 s. No score, because nobody clearly does it. For 3 players the rod clearly goes the other way | - |
| Adaption | Is a way closed more after it got twice its share of the passes? No score: over all players +0.1 points, luck alone gives up to 1.8 | - |

The two halves are from only 12 players with 24 holds or more. None of the scores goes together with more stopped passes yet (coverage −0.09, hard to read −0.04, total +0.07, where ±1 would be a perfect link). And between the players the share of stopped passes does not differ more than luck does. So take the scores as a description, not as a ranking.

## Offence: where do the passes go?

![Where the passes went and why they failed](pictures/f_ends.png)

108 passes got past the 5-rod but were not caught. In 60 of them the own 3-rod was not where the ball came, in 46 it was there and did not hold the ball. That part does not depend on the other 5-rod at all.

![Caught passes by player](pictures/f_players.png)

![Wall and lane by player](pictures/f_mix.png)

Nobody has a favourite between wall and lane that is more than luck, and nobody repeats or changes the way more than chance.

![Waiting time by player](pictures/f_wait.png)

87 of the 736 passes and shots came after more than 10 s.

## Does the passer read the hole?

No, and it would not help him to look earlier.

![Caught passes when the way was open or closed](pictures/f_hole.png)

The way that was played is open 63% of the time anyway. At the decision it was open in 65% of the passes, at the hit in 60%, when the ball got there in 67%. The choices were worth +4 points, and 13 were possible.

![How long a hole stays open](pictures/f_life.png)

An open wall or lane stays open for 0.23 s in the middle (half of the times 0.13 to 0.37 s). After 0.2 s nothing is left of what was seen, except the habit of where he likes to stand.

![Worth of a hole by how early it is seen](pictures/f_lead.png)

The later the choice, the better. A hole that was open 0.2 s before the hit, about the last moment at which a person can still choose, was worth 9 points, with a range of 2 to 16. For that a passer must be able to play both ways from the same run.

**The live forecast does not find better passes yet.** Its best way was taken in 282 of the real passes: 48% caught. At the others: 47%. The numbers it shows are right on average, but they change too fast. Take the strips on the screen as a hint.

## Does the pass give itself away?

![How well wall and lane can be told apart before the hit](pictures/f_give.png)

A defender needs about 0.2 s to see and move. At that time he knows nothing, so waiting to see it does not work. He must choose, and choose differently each time.

There is one small sign. On a lane pass the own 3-rod starts to leave the wall just before the hit, on a wall pass it stays there:

![Movement of the own 3-rod before the hit](pictures/f_tell.png)

## Shots at goal from the 5-rod

![Shots at goal and what they are worth](pictures/f_shots.png)

- 13 of 65 shots went in, 20% (it could be 13% to 29%). Some of them were passes along the wall that bounced into the goal.
- From the passing place through the lane it was 9 of 34, from further in 4 of 31. This difference can be luck.
- With the numbers from [rod-value.md](rod-value.md) one shot is worth +0.17 goals and one pass +0.12. Shots that the 5-rod stopped look like stopped passes, so they are missing here. About 20 of those balls may have been shots; then a shot is worth about +0.11. Either way: about the same as a pass.
- Such a shot goes through the same hole as a lane pass. A defender who stands on the lane closes both.

## What to train

For the passer:

1. **One run, two passes.** Practise wall and lane from exactly the same run, and decide as late as you can.
2. **Get the 3-rod there.** One of six passes is lost after it has beaten the 5-rod. That part is only up to you.
3. **Shoot now and then.** It is worth about as much as a pass, and goes through the same hole as a lane pass.

For the defender:

1. **Never both.** Do not look for a place in between: it closes neither the wall nor the lane.
2. **Do not wait to see it.** Mix wall and lane at random, and move often.
3. **Stay near the wall.** The outer man was far from it for 15% of the time.

Two hints that point the same way, but are not proof:

![Stopped passes when the rod stood still, and when the outer man was far away](pictures/f_keep.png)

What made no clear difference: how long he waits, how long the last run is, and where it starts.

![Groups without a clear difference](pictures/f_nodiff.png)

## Fair test on new videos

Two videos that were not used for any number above: the Semi-Pro final (37 minutes) and 15 minutes of the 2026 HBF Mesterskab, double. Nothing was changed for them.

| What | Five videos | New videos |
|---|--:|--:|
| Passes | 671 | 73 |
| Caught / stopped by the 5-rod | 47% / 37% | 45% / 40% |
| Caught when the way was open / closed at the decision | 49% / 47% | 49% / 50% |
| ... at the hit | 56% / 38% | 53% / 41% |
| ... when the ball got there | 64% / 25% | 64% / 22% |
| The widest hole is still open after 0.7 s | 76% | 80% |
| Shots at goal that went in | 13 of 65 | 2 of 6 |

The numbers on the screen (what players usually do, without knowing these players) were right on average:

| The forecast said | under 40% | 40-50% | 50-60% | 60-70% | 70-80% | over 80% |
|---|--:|--:|--:|--:|--:|--:|
| It was open | 19% | 51% | 58% | 63% | 74% | 91% |

So all of it holds, but 73 passes are few: the difference at the hit could be luck in the new videos alone.

## Every player

The clearest sign for each defender. It says how often the way was open when it looked like this, against usually.

| Defender | When you see | Play | Open | Usually |
|---|---|---|--:|--:|
| [2015 final, black T-shirt](#2015-final-black-t-shirt) | outer man: far from the wall, 5-rod stands still: over 1 s, ball: further in | wall | 92% | 69% |
| [2015 final, green hoodie](#2015-final-green-hoodie) | outer man: far from the wall, time: 0-2 s, ball: further in | wall | 94% | 72% |
| [2019, white T-shirt](#2019-white-t-shirt) | outer man: far from the wall, 5-rod moves: not, ball: further in | wall | 85% | 59% |
| [2025, left side, first 17 minutes](#2025-left-side-first-17-minutes) | outer man: between, 5-rod moves: not | wall | 93% | 89% |
| [2025, left side, from 0:22](#2025-left-side-from-022) | outer man: on the wall, 5-rod stands still: 0.3 to 1 s, time: 0-2 s | lane | 97% | 80% |
| [2025, left side, from 0:53](#2025-left-side-from-053) | 5-rod stands still: 0.3 to 1 s, ball: further in | wall | 93% | 84% |
| [2025, white glove](#2025-white-glove) | outer man: on the wall, 5-rod stands still: 0.3 to 1 s, ball: further in | lane | 88% | 78% |
| [April 2026, black and white print](#april-2026-black-and-white-print) | outer man: far from the wall, 5-rod stands still: 0.3 to 1 s | wall | 97% | 77% |
| [April 2026, dark hoodie](#april-2026-dark-hoodie) | outer man: far from the wall, 5-rod moves: not | wall | 92% | 80% |
| [April 2026, left side, white glove](#april-2026-left-side-white-glove) | outer man: on the lane, 5-rod moves: not | lane | 75% | 64% |
| [April 2026, right side, white glove](#april-2026-right-side-white-glove) | 5-rod moves: away from the wall, ball: further in | wall | 81% | 73% |
| [April 2026, striped shirt](#april-2026-striped-shirt) | outer man: between, 5-rod moves: not, ball: further in | wall | 95% | 69% |
| [April 2026, white T-shirt](#april-2026-white-t-shirt) | outer man: far from the wall, 5-rod stands still: over 1 s | wall | 91% | 66% |
| [Dec 2026, black T-shirt and white glove](#dec-2026-black-t-shirt-and-white-glove) | outer man: on the wall, 5-rod stands still: over 1 s, time: 0-2 s | lane | 92% | 78% |
| [Dec 2026, green shirt](#dec-2026-green-shirt) | outer man: on the lane, 5-rod moves: not, time: 2-5 s | wall | 89% | 63% |
| [Dec 2026, jeans shirt](#dec-2026-jeans-shirt) | 5-rod stands still: over 1 s, time: 0-2 s | lane | 87% | 79% |
| [Dec 2026, olive T-shirt](#dec-2026-olive-t-shirt) | outer man: far from the wall, time: 2-5 s, ball: further in | wall | 88% | 71% |
| [Dec 2026, right side, from 0:15](#dec-2026-right-side-from-015) | 5-rod moves: away from the wall | lane | 89% | 81% |
| [Dec 2026, right side, from 0:48](#dec-2026-right-side-from-048) | outer man: on the wall, time: 0-2 s, ball: at the wall | lane | 91% | 55% |
| [Dec 2026, sun print](#dec-2026-sun-print) | outer man: far from the wall, time: 0-2 s, ball: further in | wall | 99% | 66% |
| [Dec 2026, white T-shirt](#dec-2026-white-t-shirt) | 5-rod stands still: 0.3 to 1 s, time: 0-2 s, ball: further in | lane | 86% | 66% |

### 2015 final, black T-shirt

![Defence with the 5-rod: 2015 final, black T-shirt](fiverod_defenders/2015_final_black_T_shirt.png)

More: [report](fiverod_defenders/2015_final_black_T_shirt.txt) · [numbers](fiverod_defenders/2015_final_black_T_shirt.json)

![Offence with the 5-rod: 2015 final, black T-shirt](passers/2015_final_black_T_shirt.png)

More: [report](passers/2015_final_black_T_shirt.txt) · [numbers](passers/2015_final_black_T_shirt.json)

### 2015 final, green hoodie

![Defence with the 5-rod: 2015 final, green hoodie](fiverod_defenders/2015_final_green_hoodie.png)

More: [report](fiverod_defenders/2015_final_green_hoodie.txt) · [numbers](fiverod_defenders/2015_final_green_hoodie.json)

![Offence with the 5-rod: 2015 final, green hoodie](passers/2015_final_green_hoodie.png)

More: [report](passers/2015_final_green_hoodie.txt) · [numbers](passers/2015_final_green_hoodie.json)

### 2019, white T-shirt

![Defence with the 5-rod: 2019, white T-shirt](fiverod_defenders/2019_white_T_shirt.png)

More: [report](fiverod_defenders/2019_white_T_shirt.txt) · [numbers](fiverod_defenders/2019_white_T_shirt.json)

![Offence with the 5-rod: 2019, white T-shirt](passers/2019_white_T_shirt.png)

More: [report](passers/2019_white_T_shirt.txt) · [numbers](passers/2019_white_T_shirt.json)

### 2025, left side, first 17 minutes

![Defence with the 5-rod: 2025, left side, first 17 minutes](fiverod_defenders/2025_left_side_first_17_minutes.png)

More: [report](fiverod_defenders/2025_left_side_first_17_minutes.txt) · [numbers](fiverod_defenders/2025_left_side_first_17_minutes.json)

### 2025, left side, from 0:22

![Defence with the 5-rod: 2025, left side, from 0:22](fiverod_defenders/2025_left_side_from_0_22.png)

More: [report](fiverod_defenders/2025_left_side_from_0_22.txt) · [numbers](fiverod_defenders/2025_left_side_from_0_22.json)

![Offence with the 5-rod: 2025, left side, from 0:22](passers/2025_left_side_from_0_22.png)

More: [report](passers/2025_left_side_from_0_22.txt) · [numbers](passers/2025_left_side_from_0_22.json)

### 2025, left side, from 0:53

![Defence with the 5-rod: 2025, left side, from 0:53](fiverod_defenders/2025_left_side_from_0_53.png)

More: [report](fiverod_defenders/2025_left_side_from_0_53.txt) · [numbers](fiverod_defenders/2025_left_side_from_0_53.json)

![Offence with the 5-rod: 2025, left side, from 0:53](passers/2025_left_side_from_0_53.png)

More: [report](passers/2025_left_side_from_0_53.txt) · [numbers](passers/2025_left_side_from_0_53.json)

### 2025, white glove

![Defence with the 5-rod: 2025, white glove](fiverod_defenders/2025_white_glove.png)

More: [report](fiverod_defenders/2025_white_glove.txt) · [numbers](fiverod_defenders/2025_white_glove.json)

![Offence with the 5-rod: 2025, white glove](passers/2025_white_glove.png)

More: [report](passers/2025_white_glove.txt) · [numbers](passers/2025_white_glove.json)

### April 2026, black and white print

![Defence with the 5-rod: April 2026, black and white print](fiverod_defenders/April_2026_black_and_white_print.png)

More: [report](fiverod_defenders/April_2026_black_and_white_print.txt) · [numbers](fiverod_defenders/April_2026_black_and_white_print.json)

![Offence with the 5-rod: April 2026, black and white print](passers/April_2026_black_and_white_print.png)

More: [report](passers/April_2026_black_and_white_print.txt) · [numbers](passers/April_2026_black_and_white_print.json)

### April 2026, dark hoodie

![Defence with the 5-rod: April 2026, dark hoodie](fiverod_defenders/April_2026_dark_hoodie.png)

More: [report](fiverod_defenders/April_2026_dark_hoodie.txt) · [numbers](fiverod_defenders/April_2026_dark_hoodie.json)

![Offence with the 5-rod: April 2026, dark hoodie](passers/April_2026_dark_hoodie.png)

More: [report](passers/April_2026_dark_hoodie.txt) · [numbers](passers/April_2026_dark_hoodie.json)

### April 2026, left side, white glove

![Defence with the 5-rod: April 2026, left side, white glove](fiverod_defenders/April_2026_left_side_white_glove.png)

More: [report](fiverod_defenders/April_2026_left_side_white_glove.txt) · [numbers](fiverod_defenders/April_2026_left_side_white_glove.json)

### April 2026, right side, from 1:01

![Offence with the 5-rod: April 2026, right side, from 1:01](passers/April_2026_right_side_from_1_01.png)

More: [report](passers/April_2026_right_side_from_1_01.txt) · [numbers](passers/April_2026_right_side_from_1_01.json)

### April 2026, right side, white glove

![Defence with the 5-rod: April 2026, right side, white glove](fiverod_defenders/April_2026_right_side_white_glove.png)

More: [report](fiverod_defenders/April_2026_right_side_white_glove.txt) · [numbers](fiverod_defenders/April_2026_right_side_white_glove.json)

![Offence with the 5-rod: April 2026, right side, white glove](passers/April_2026_right_side_white_glove.png)

More: [report](passers/April_2026_right_side_white_glove.txt) · [numbers](passers/April_2026_right_side_white_glove.json)

### April 2026, striped shirt

![Defence with the 5-rod: April 2026, striped shirt](fiverod_defenders/April_2026_striped_shirt.png)

More: [report](fiverod_defenders/April_2026_striped_shirt.txt) · [numbers](fiverod_defenders/April_2026_striped_shirt.json)

![Offence with the 5-rod: April 2026, striped shirt](passers/April_2026_striped_shirt.png)

More: [report](passers/April_2026_striped_shirt.txt) · [numbers](passers/April_2026_striped_shirt.json)

### April 2026, white T-shirt

![Defence with the 5-rod: April 2026, white T-shirt](fiverod_defenders/April_2026_white_T_shirt.png)

More: [report](fiverod_defenders/April_2026_white_T_shirt.txt) · [numbers](fiverod_defenders/April_2026_white_T_shirt.json)

![Offence with the 5-rod: April 2026, white T-shirt](passers/April_2026_white_T_shirt.png)

More: [report](passers/April_2026_white_T_shirt.txt) · [numbers](passers/April_2026_white_T_shirt.json)

### Dec 2026, black T-shirt and white glove

![Defence with the 5-rod: Dec 2026, black T-shirt and white glove](fiverod_defenders/Dec_2026_black_T_shirt_and_white_glove.png)

More: [report](fiverod_defenders/Dec_2026_black_T_shirt_and_white_glove.txt) · [numbers](fiverod_defenders/Dec_2026_black_T_shirt_and_white_glove.json)

![Offence with the 5-rod: Dec 2026, black T-shirt and white glove](passers/Dec_2026_black_T_shirt_and_white_glove.png)

More: [report](passers/Dec_2026_black_T_shirt_and_white_glove.txt) · [numbers](passers/Dec_2026_black_T_shirt_and_white_glove.json)

### Dec 2026, green shirt

![Defence with the 5-rod: Dec 2026, green shirt](fiverod_defenders/Dec_2026_green_shirt.png)

More: [report](fiverod_defenders/Dec_2026_green_shirt.txt) · [numbers](fiverod_defenders/Dec_2026_green_shirt.json)

### Dec 2026, jeans shirt

![Defence with the 5-rod: Dec 2026, jeans shirt](fiverod_defenders/Dec_2026_jeans_shirt.png)

More: [report](fiverod_defenders/Dec_2026_jeans_shirt.txt) · [numbers](fiverod_defenders/Dec_2026_jeans_shirt.json)

![Offence with the 5-rod: Dec 2026, jeans shirt](passers/Dec_2026_jeans_shirt.png)

More: [report](passers/Dec_2026_jeans_shirt.txt) · [numbers](passers/Dec_2026_jeans_shirt.json)

### Dec 2026, olive T-shirt

![Defence with the 5-rod: Dec 2026, olive T-shirt](fiverod_defenders/Dec_2026_olive_T_shirt.png)

More: [report](fiverod_defenders/Dec_2026_olive_T_shirt.txt) · [numbers](fiverod_defenders/Dec_2026_olive_T_shirt.json)

![Offence with the 5-rod: Dec 2026, olive T-shirt](passers/Dec_2026_olive_T_shirt.png)

More: [report](passers/Dec_2026_olive_T_shirt.txt) · [numbers](passers/Dec_2026_olive_T_shirt.json)

### Dec 2026, right side, from 0:15

![Defence with the 5-rod: Dec 2026, right side, from 0:15](fiverod_defenders/Dec_2026_right_side_from_0_15.png)

More: [report](fiverod_defenders/Dec_2026_right_side_from_0_15.txt) · [numbers](fiverod_defenders/Dec_2026_right_side_from_0_15.json)

### Dec 2026, right side, from 0:48

![Defence with the 5-rod: Dec 2026, right side, from 0:48](fiverod_defenders/Dec_2026_right_side_from_0_48.png)

More: [report](fiverod_defenders/Dec_2026_right_side_from_0_48.txt) · [numbers](fiverod_defenders/Dec_2026_right_side_from_0_48.json)

![Offence with the 5-rod: Dec 2026, right side, from 0:48](passers/Dec_2026_right_side_from_0_48.png)

More: [report](passers/Dec_2026_right_side_from_0_48.txt) · [numbers](passers/Dec_2026_right_side_from_0_48.json)

### Dec 2026, sun print

![Defence with the 5-rod: Dec 2026, sun print](fiverod_defenders/Dec_2026_sun_print.png)

More: [report](fiverod_defenders/Dec_2026_sun_print.txt) · [numbers](fiverod_defenders/Dec_2026_sun_print.json)

![Offence with the 5-rod: Dec 2026, sun print](passers/Dec_2026_sun_print.png)

More: [report](passers/Dec_2026_sun_print.txt) · [numbers](passers/Dec_2026_sun_print.json)

### Dec 2026, white T-shirt

![Defence with the 5-rod: Dec 2026, white T-shirt](fiverod_defenders/Dec_2026_white_T_shirt.png)

More: [report](fiverod_defenders/Dec_2026_white_T_shirt.txt) · [numbers](fiverod_defenders/Dec_2026_white_T_shirt.json)

![Offence with the 5-rod: Dec 2026, white T-shirt](passers/Dec_2026_white_T_shirt.png)

More: [report](passers/Dec_2026_white_T_shirt.txt) · [numbers](passers/Dec_2026_white_T_shirt.json)

## All numbers

**Scores of the defenders** (in brackets: where it could be with other holds)

| Defender | Coverage | Hard to read | Total | Race | Adaption (by luck) | Passes stopped |
|---|--:|--:|--:|--:|--:|--:|
| April 2026, left side, white glove | **58** (43-73) | **64** (45-84) | **69** (49-90) | +7 mm | +0.5 (10.7) | 7 of 19 |
| April 2026, white T-shirt | **41** (28-54) | **59** (42-77) | **62** (44-79) | +16 mm | +3.3 (3.9) | 11 of 25 |
| Dec 2026, white T-shirt | **30** (20-40) | **70** (58-83) | **62** (50-74) | +7 mm | −2.3 (6.3) | 22 of 67 |
| Dec 2026, green shirt | **65** (49-81) | **53** (32-75) | **60** (38-81) | −5 mm | +11.9 (25.0) | 4 of 10 |
| 2019, white T-shirt | **48** (35-62) | **59** (41-77) | **58** (40-76) | −29 mm | −2.0 (13.4) | 10 of 20 |
| Dec 2026, right side, from 0:48 | **58** (41-74) | **53** (31-76) | **57** (34-80) | +14 mm | - | 2 of 6 |
| April 2026, right side, white glove | **57** (41-73) | **54** (33-75) | **56** (35-78) | −8 mm | −23.8 (26.0) | 4 of 10 |
| 2015 final, black T-shirt | **45** (33-56) | **53** (36-71) | **55** (37-73) | −38 mm | −7.3 (8.3) | 8 of 29 |
| April 2026, striped shirt | **63** (50-76) | **46** (29-63) | **54** (36-71) | +3 mm | +0.2 (5.9) | 5 of 22 |
| 2025, left side, from 0:22 | **63** (46-79) | **44** (24-64) | **52** (32-73) | −12 mm | −5.1 (18.3) | 2 of 14 |
| Dec 2026, jeans shirt | **55** (44-67) | **47** (25-70) | **52** (30-75) | −6 mm | +4.9 (8.5) | 14 of 41 |
| Dec 2026, olive T-shirt | **38** (24-51) | **54** (39-69) | **50** (34-65) | +13 mm | −5.1 (8.5) | 20 of 51 |
| April 2026, black and white print | **52** (42-61) | **48** (34-61) | **47** (33-61) | +14 mm | +8.6 (8.1) | 22 of 51 |
| Dec 2026, black T-shirt and white glove | **26** (12-39) | **62** (47-76) | **46** (31-62) | −12 mm | −3.9 (6.0) | 18 of 48 |
| Dec 2026, right side, from 0:15 | **78** (61-95) | **26** (5-47) | **45** (24-66) | +25 mm | - | 3 of 7 |
| 2025, white glove | **43** (33-53) | **46** (32-61) | **44** (30-57) | −1 mm | −5.8 (8.4) | 21 of 56 |
| April 2026, dark hoodie | **42** (25-58) | **47** (27-67) | **44** (24-64) | +5 mm | −18.8 (12.3) | 2 of 13 |
| 2025, left side, from 0:53 | **50** (36-64) | **42** (22-61) | **40** (19-60) | −21 mm | +5.6 (6.3) | 9 of 20 |
| 2015 final, green hoodie | **43** (27-58) | **44** (28-60) | **37** (22-52) | +8 mm | +4.9 (10.3) | 22 of 48 |
| Dec 2026, sun print | **38** (25-51) | **47** (33-61) | **34** (20-48) | −9 mm | −0.1 (10.2) | 28 of 61 |
| 2025, left side, first 17 minutes | **59** (42-76) | **34** (14-54) | **32** (12-52) | 0 mm | −0.6 (11.2) | 5 of 14 |

**How often is each way open, and where does the outer man stand?**

| Defender | Wall open | Lane open | Inside open | On the wall | Between | On the lane | Far away | Holds | Seconds |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 2015 final, black T-shirt | **66%** | 66% | 47% | 34% | 12% | 34% | 20% | 35 | 190 |
| 2015 final, green hoodie | **73%** | 59% | 61% | 27% | 11% | 41% | 22% | 58 | 535 |
| 2019, white T-shirt | 56% | **69%** | 62% | 44% | 9% | 31% | 17% | 25 | 128 |
| 2025, left side, first 17 minutes | **88%** | 32% | 69% | 12% | 15% | 68% | 5% | 18 | 110 |
| 2025, left side, from 0:22 | 37% | **80%** | 36% | 63% | 3% | 20% | 15% | 16 | 47 |
| 2025, left side, from 0:53 | **85%** | 41% | 69% | 15% | 14% | 59% | 13% | 23 | 200 |
| 2025, white glove | 52% | **78%** | 55% | 48% | 8% | 22% | 22% | 70 | 357 |
| April 2026, black and white print | **73%** | 53% | 58% | 27% | 12% | 47% | 14% | 62 | 388 |
| April 2026, dark hoodie | **78%** | 56% | 62% | 22% | 14% | 44% | 20% | 14 | 69 |
| April 2026, left side, white glove | **66%** | 57% | 50% | 34% | 14% | 43% | 9% | 20 | 41 |
| April 2026, right side, white glove | **69%** | 54% | 52% | 31% | 16% | 46% | 7% | 13 | 72 |
| April 2026, striped shirt | **71%** | 50% | 50% | 29% | 18% | 50% | 3% | 28 | 168 |
| April 2026, white T-shirt | 66% | **68%** | 53% | 34% | 13% | 32% | 21% | 30 | 179 |
| Dec 2026, black T-shirt and white glove | 63% | **78%** | 63% | 37% | 6% | 22% | 35% | 56 | 400 |
| Dec 2026, green shirt | **63%** | 52% | 53% | 37% | 8% | 48% | 8% | 16 | 99 |
| Dec 2026, jeans shirt | 48% | **79%** | 32% | 52% | 20% | 21% | 7% | 43 | 328 |
| Dec 2026, olive T-shirt | **74%** | 62% | 58% | 26% | 12% | 38% | 23% | 55 | 396 |
| Dec 2026, right side, from 0:15 | 21% | **86%** | 16% | 79% | 5% | 14% | 1% | 12 | 63 |
| Dec 2026, right side, from 0:48 | **64%** | 59% | 49% | 36% | 17% | 41% | 5% | 14 | 40 |
| Dec 2026, sun print | 64% | **68%** | 67% | 36% | 8% | 32% | 24% | 70 | 445 |
| Dec 2026, white T-shirt | 66% | **70%** | 62% | 34% | 9% | 30% | 27% | 85 | 342 |

**How easy to read?** Open way for a passer who ...

| Defender | plays any way | the usually open way | widest hole | knows the habits | and waits |
|---|--:|--:|--:|--:|--:|
| 2015 final, black T-shirt | 61% | 68% | 74% | 73% | 82% |
| 2015 final, green hoodie | 64% | 72% | 81% | 80% | 88% |
| 2019, white T-shirt | 63% | 72% | 68% | 71% | 74% |
| 2025, left side, first 17 minutes | 63% | 89% | 85% | 89% | 86% |
| 2025, left side, from 0:22 | 55% | 80% | 81% | 77% | 83% |
| 2025, left side, from 0:53 | 64% | 84% | 81% | 83% | 85% |
| 2025, white glove | 63% | 78% | 74% | 77% | 76% |
| April 2026, black and white print | 62% | 77% | 72% | 76% | 80% |
| April 2026, dark hoodie | 64% | 80% | 76% | 78% | 85% |
| April 2026, left side, white glove | 57% | 57% | 62% | 56% | 47% |
| April 2026, right side, white glove | 60% | 73% | 70% | 68% | 55% |
| April 2026, striped shirt | 58% | 69% | 70% | 72% | 81% |
| April 2026, white T-shirt | 61% | 65% | 68% | 68% | 75% |
| Dec 2026, black T-shirt and white glove | 69% | 78% | 74% | 76% | 80% |
| Dec 2026, green shirt | 56% | 63% | 72% | 68% | 66% |
| Dec 2026, jeans shirt | 53% | 79% | 82% | 80% | 83% |
| Dec 2026, olive T-shirt | 64% | 71% | 76% | 74% | 71% |
| Dec 2026, right side, from 0:15 | 42% | 81% | 72% | 79% | 75% |
| Dec 2026, right side, from 0:48 | 55% | 52% | 76% | 66% | 81% |
| Dec 2026, sun print | 67% | 62% | 82% | 80% | 87% |
| Dec 2026, white T-shirt | 66% | 66% | 72% | 71% | 72% |
| **All** | **60%** | **72%** | **75%** | **74%** | **77%** |

**The passers**

| Passer | Passes | Caught (could be) | Stopped by 5-rod | Lost later | Wall | Lane | Inside | Middle | Shots | Goals |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 2019, white T-shirt | 22 | **64%** (46-78%) | 32% | 5% | 6/8 | 6/8 | 2/6 | - | 5 | 0 |
| 2025, white glove | 48 | **58%** (46-69%) | 33% | 8% | 12/21 | 11/19 | 4/6 | 1/2 | 1 | 0 |
| April 2026, right side, from 1:01 | 19 | **53%** (35-70%) | 37% | 11% | 3/7 | 3/7 | 3/4 | 1/1 | 0 | 0 |
| April 2026, white T-shirt | 23 | **52%** (36-68%) | 39% | 9% | 4/10 | 8/11 | 0/2 | - | 3 | 1 |
| April 2026, black and white print | 47 | **51%** (39-63%) | 34% | 15% | 5/13 | 12/20 | 7/9 | 0/5 | 9 | 2 |
| Dec 2026, sun print | 57 | **51%** (40-61%) | 30% | 19% | 10/18 | 15/27 | 3/7 | 1/5 | 3 | 0 |
| April 2026, dark hoodie | 10 | **50%** (27-73%) | 40% | 10% | 0/3 | 4/5 | 1/1 | 0/1 | 1 | 0 |
| Dec 2026, right side, from 0:48 | 10 | **50%** (27-73%) | 40% | 10% | 1/5 | 3/3 | 1/2 | - | 0 | 0 |
| 2015 final, green hoodie | 29 | **48%** (34-63%) | 28% | 24% | 7/9 | 6/14 | 1/2 | 0/4 | 9 | 2 |
| 2015 final, black T-shirt | 48 | **48%** (36-60%) | 46% | 6% | 11/22 | 6/16 | 2/2 | 4/8 | 4 | 0 |
| Dec 2026, black T-shirt and white glove | 42 | **48%** (35-60%) | 38% | 14% | 8/14 | 12/26 | - | 0/2 | 2 | 1 |
| Dec 2026, olive T-shirt | 45 | **47%** (35-59%) | 38% | 16% | 16/27 | 5/15 | 0/2 | 0/1 | 2 | 0 |
| April 2026, right side, white glove | 13 | **46%** (26-68%) | 15% | 38% | 1/4 | 2/5 | 2/3 | 1/1 | 0 | 0 |
| 2025, left side, from 0:53 | 24 | **46%** (30-62%) | 42% | 12% | 4/7 | 6/13 | 0/1 | 1/3 | 2 | 0 |
| Dec 2026, jeans shirt | 50 | **42%** (31-54%) | 36% | 22% | 8/17 | 11/28 | 2/4 | 0/1 | 7 | 1 |
| 2025, left side, from 0:22 | 24 | **38%** (23-54%) | 33% | 29% | 1/8 | 8/14 | 0/2 | - | 4 | 0 |
| April 2026, striped shirt | 28 | **36%** (23-51%) | 46% | 18% | 6/18 | 4/10 | - | - | 1 | 1 |
| Dec 2026, white T-shirt | 75 | **33%** (25-43%) | 44% | 23% | 11/26 | 12/41 | 1/3 | 1/5 | 6 | 3 |

Wall, lane, inside, middle: caught / played.

| Passer | Passes after | Half between | Last run starts | Run-up | Reading | Took the best way | Own 3-rod before a lane pass / wall pass |
|---|--:|--:|--:|--:|--:|--:|--:|
| 2015 final, black T-shirt | 7.1 s | 5.5-9.3 s | 16 cm from the wall | 0.20 s | +3 of 10 | 20 of 40 | +3 / 0 mm |
| 2015 final, green hoodie | 4.7 s | 1.1-5.6 s | 15 cm from the wall | 0.37 s | +5 of 9 | 15 of 25 | +5 / 0 mm |
| 2019, white T-shirt | 4.1 s | 3.3-6.8 s | 14 cm from the wall | 0.27 s | - | - | +1 / 0 mm |
| 2025, left side, from 0:22 | 4.6 s | 3.0-6.6 s | 13 cm from the wall | 0.23 s | +6 of 15 | 14 of 24 | +18 / −6 mm |
| 2025, left side, from 0:53 | 5.5 s | 2.8-7.6 s | 14 cm from the wall | 0.22 s | +7 of 17 | 12 of 21 | +4 / 0 mm |
| 2025, white glove | 4.9 s | 2.5-6.6 s | 14 cm from the wall | 0.27 s | +4 of 19 | 24 of 46 | −4 / −1 mm |
| April 2026, black and white print | 6.9 s | 4.8-8.5 s | 12 cm from the wall | 0.23 s | +1 of 13 | 15 of 42 | +22 / 0 mm |
| April 2026, dark hoodie | 8.2 s | 2.6-10.1 s | 13 cm from the wall | 0.40 s | +4 of 15 | 5 of 9 | - |
| April 2026, right side, from 1:01 | 3.0 s | 2.1-3.9 s | 9 cm from the wall | 0.47 s | +2 of 12 | 8 of 18 | 0 / −5 mm |
| April 2026, right side, white glove | 6.1 s | 5.0-6.9 s | 15 cm from the wall | 0.33 s | −1 of 15 | 4 of 12 | - |
| April 2026, striped shirt | 6.6 s | 5.0-9.3 s | 14 cm from the wall | 0.34 s | +6 of 14 | 19 of 28 | +14 / 0 mm |
| April 2026, white T-shirt | 6.9 s | 5.0-8.6 s | 11 cm from the wall | 0.13 s | 0 of 14 | 10 of 23 | −1 / −8 mm |
| Dec 2026, black T-shirt and white glove | 4.8 s | 2.5-9.4 s | 15 cm from the wall | 0.33 s | +3 of 14 | 21 of 40 | 0 / −1 mm |
| Dec 2026, jeans shirt | 4.1 s | 2.6-6.9 s | 17 cm from the wall | 0.37 s | +3 of 16 | 19 of 40 | +13 / −1 mm |
| Dec 2026, olive T-shirt | 5.0 s | 3.0-6.6 s | 12 cm from the wall | 0.50 s | +5 of 9 | 29 of 44 | +10 / −2 mm |
| Dec 2026, right side, from 0:48 | 7.0 s | 4.8-9.7 s | 17 cm from the wall | 0.23 s | +7 of 14 | 4 of 10 | - |
| Dec 2026, sun print | 5.5 s | 3.7-7.4 s | 12 cm from the wall | 0.33 s | +3 of 10 | 21 of 52 | +3 / 0 mm |
| Dec 2026, white T-shirt | 7.0 s | 4.5-9.7 s | 18 cm from the wall | 0.47 s | +4 of 13 | 34 of 70 | +5 / 0 mm |

Reading: points that the chosen ways are open more often than any way, of the points that were possible.

**Why passes fail**

| Way | Passes | Caught | 5-rod: already closed | closed before the hit | got there after it | looked open | 3-rod not there | 3-rod did not hold it |
|---|--:|--:|--:|--:|--:|--:|--:|--:|
| wall | 265 | 129 | 27 | 36 | 22 | 21 | 13 | 16 |
| lane | 296 | 142 | 36 | 19 | 21 | 24 | 30 | 24 |
| inside | 63 | 31 | 5 | 3 | 1 | 6 | 11 | 5 |
| middle | 47 | 12 | 11 | 5 | 2 | 10 | 6 | 1 |
| **all** | 671 | 314 | 79 | 63 | 46 | 61 | 60 | 46 |

Files: [fiverod_defenders/scores.csv](fiverod_defenders/scores.csv), [passers/passers.csv](passers/passers.csv), [passers/passes.csv](passers/passes.csv) (every pass and shot), [holds.npz](holds.npz) (every hold, `foos.fiverod.load`).

## In FoosEye

- The app has a new switch **Open ways**: three strips on the field between the 5-rods, on the side of the ball. The fuller, the more likely the way is open when a pass gets there, green from 75%. It is on in the analytics view, and off in the picture that goes out until you switch it on.
- Analytics shows the same as a graph, and the tab **Players** has a sheet for every defender and every passer.
- `run.py` writes a report, a picture and a `.json` for each of them, and a table with all passes. Saved games keep all holds.
- The key `s` (another shooter) also starts a new sheet for his 5-rod.

## Limits

- 236 of the 972 holds had no pass or shot that could be judged: most of these balls rolled away or were lost before the hit.
- One pass can be judged wrong. The ball is seen 25 to 60 times a second, and a hard pass passes the 5-rod in 0.1 s. In 61 of 249 stopped passes the pictures show room beside the foot.
- The decision is taken as 0.3 s before the last sideways run of the ball starts. That number is from Aslak, for shots.
- Bank passes and passes backwards are not judged on their own.
- The forecast of a shot at goal (5-rod, 2-rod and goalkeeper at the same time) was tried and left out: with 65 shots it cannot be checked, and it did not point to the goals.
- Coverage counts ways, not hands: how well somebody blocks a ball that hits the foot is not in it.

## Next ideas

- More passes for each player. To tell a good passer (55%) from an average one (47%) takes about 300 passes of the same player.
- The same questions for the 2-rod and the goalkeeper with the ball.
