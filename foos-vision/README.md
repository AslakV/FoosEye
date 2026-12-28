# FoosEye

Watches a Bonzini table through any camera, live stream or video file and works out what is happening.
No AI and no trained models: only geometry, colours and rules. It runs offline.

One program, two ways to use it: a window, and the command line.

## Start

**Windows**: double-click `FoosEye.bat`. It needs Python from [python.org](https://www.python.org/downloads) (tick "Add python.exe to PATH").
The first start installs the rest in the folder `.venv` and takes a few minutes. Later starts take a few seconds.
You can also drop a video file on it.

**By hand, or on Mac and Linux**

    pip install -r requirements.txt
    pip install -r requirements-extra.txt           links (YouTube, Facebook ...) and the virtual camera
    python fooseye.py                               the window
    python fooseye.py check                         is everything there?

The window is a page from your own computer (`http://127.0.0.1:8400`), shown in Edge or Chrome without the browser around it.
Nothing is sent to the internet. Close the window and the program ends after a few seconds. A match that is running is saved first.
If the computer or the program is stopped the hard way, the video so far is found at the next start and kept as `rescued_....mp4`.

## What goes in

| Input | How |
|---|---|
| Webcam or capture card | choose it from the list, or `0`, `1` ... on the command line |
| Video file | mp4, mkv, mov, avi, webm, wmv, ts and what else ffmpeg can read |
| YouTube, Facebook, Twitch | paste the link. A live stream is watched live. A finished video is first saved to the folder `downloads`. `&t=90s` in the link is where it starts |
| Network camera or phone app | `rtsp://...`, or an address that ends with `.m3u8` |

Use links only for your own videos, or if the owner allows it.

## What goes out

The picture that goes out is 1 second behind (Settings, "Delay"), so that shots and goals are known in time for the graphics.

| Output | How |
|---|---|
| OBS, best way | add a **browser source** with `http://127.0.0.1:8400/live`, 1920 x 1080 |
| OBS or VLC, second way | a media source with `http://127.0.0.1:8400/live.mjpg` |
| Teams, Zoom, OBS | the **virtual camera** (OBS must be installed, it brings the camera with it) |
| Video file | **Record**, the picture with graphics as mp4 |
| Another computer in the network | start with `--lan`. Others can see the outgoing picture, nothing else |

There is no sound in any of them. Take the sound from the camera or a microphone in OBS.

## The window

**Live** is the picture that goes out, with a switch for every graphic. A switch works at once, also while you are on air:
scoreboard, possession clock, line behind the ball, ball speed, type of shot, way of the shot, goal banner, replay after a goal,
where the ball is going, rod with the ball, open goal, small table from above, figures and logo. Buttons show a replay of the last shot
or the last 8 seconds, and cards with the statistics or a map of the goals. Names and points can be typed or corrected.
The replay after a goal starts by itself. If the ball is played again before it is over, it goes straight to the shot and then back to the game.

**Analytics** is only for you and is never sent out. It has the same switches as Live, but remembers its own. It shows the rod that has
the ball right now with its numbers, and the open part of the goal when that is a 3-rod. **Point at any rod** to see its numbers, click to keep it there.
Beside it: both teams, all rods, what every rod earned ([What the rods earned](#what-the-rods-earned)),
where the goals went in, and what is known about the goalies and shooters. Count this game, this match or everything.

**Loading** is shown in the picture box: which step (get the video, find the table, start), how far it is, and for a link how much is loaded and how long it still takes.

**Goals and statistics**: the details of a goal stay on the picture until its replay is over. They stand at the bottom, or at the top if the ball went into the goal at
the bottom. On the statistics and the goal map each team is on the side where its players stand in the picture.

**Preview and pop-out**, under the picture in both views. *Preview off* hides the picture. What goes out goes on, and so do the numbers. The
program then draws nothing for the window, so it can measure more pictures. *Pop out* puts the picture in a window of its own, for example
on a second screen. Both views can be out at the same time. Double-click there for the full screen. Pointing at a rod works there too, and the numbers show in the
main window under Analytics. Close it, and the picture is back. FoosEye ends when the last of its windows is closed.

**When the computer is too slow**: with a camera, some pictures are only recorded and not measured. A video file does the same, and if that is not enough it plays
a little slower instead of stopping again and again; the top line then says "plays at 80%". What helps: mains instead of battery, the power mode "Best performance"
in Windows, no other heavy programs, and *Preview off*. The file `speed.log` beside the program says every 10 seconds how many pictures were shown and measured, and what took long.

**Practice** has two buttons.

- *Record the next match*: it waits for the kick-off, records until the match is over and opens the review.
- *Start shooting*: only shots at the goal, no match. It counts goals, places, speed and type of every shot until you stop.

**Games** has every saved game. In the review you can jump to every goal, shot, missed chance, lost pass, hard catch and too long
possession as a clip in slow motion, for one team or both, go picture by picture, switch the graphics on and off, and add your own notes.
"What stood out" says for each team what went well and what to work on. It only says something when it happened often enough.
Keys: space = play, arrows = 2 seconds, `,` and `.` = one picture.

**Settings**: quality of the saved video, folder, size and delay of the outgoing picture, replay speed, camera.

## Saved games

Every match is saved by itself when it is over, as one file `games/2026-12-27_142422_match.foos`. If you stop in the middle, the part so far is saved.
When a match begins is often clear only at the first goal, so everything is recorded all the time and the match is cut out afterwards.

A `.foos` file is an ordinary zip file. Rename it to `.zip` to look inside:

| File | What is in it |
|---|---|
| `video.mp4` | the pictures, upright, without graphics |
| `track.npz` | for every measured picture: place and speed of the ball, sideways place and angle of all 8 rods, hands, possession, score, open goal (`open`, `soon`, and `_chip` for the two chips back into the centre). `video_t` has the time of every picture of the video |
| `events.json` | shots, passes, goals, catches and breaks, with grip, hit, style, speed and the way of the ball in metres |
| `stats.json`, `report.txt` | numbers for every rod, both teams and every game, and every ball: who had it, how long, where it went |
| `table.json` | where the camera is and the measures of the table, to go from metres to picture points and back |
| `possessions.npz` | every time a 3-rod had the ball, for the goalie and shooter analysis |
| `notes.json`, `about.json` | clips and your notes; names, day, result |

All times are seconds from the first picture of the video. (Only `possessions.npz` counts from the start of the recording; `possessions_begin_at` in
`about.json` is the difference.) The video is in there on purpose: numbers alone can only teach a later model what
FoosEye already sees. With the pictures you can also train it to see better.

An hour of 720p is about 0.5 GB with "Normal". Choose "Best" if you want to train with the pictures later (about twice as big).

**Taking a game apart** (button in the review, or on the command line):

    python fooseye.py games export games/*.foos --to training --pictures 200

gives `track.csv` and `events.csv` for a spreadsheet, the video, clips of the goals, and pictures with labels: the place of the ball and every
figure, as YOLO files and as `labels.jsonl` with foot, head and angle. The labels come from FoosEye itself, so look through them before you train
with them. In Python:

    from foos.app.archive import Replay
    g = Replay("games/2026-12-27_142422_match.foos")
    g.events, g.stats, g.notes            # what happened
    g.track["ball"], g.track["angle"]     # every measured picture
    picture = g.frame(300)                # picture 300 of the video
    m = g.moment(12.5)                    # everything at 12.5 seconds

## Command line

    python fooseye.py stream 0 --record evening.mp4 --red "Anna and Bo" --blue "Carl and Dan"     without a window, for OBS
    python fooseye.py stream LINK --show score,clock,goal,replay --virtual-camera
    python fooseye.py analyse match.mp4                      work through a video as fast as possible
    python fooseye.py games                                  the saved games
    python fooseye.py games show FILE                        the report. --json for all numbers
    python fooseye.py games export FILE --video --clips      take it apart
    python fooseye.py games render FILE out.mp4              the whole game as a video with graphics
    python fooseye.py fetch LINK                             only save the video behind a link
    python fooseye.py value                                  what is the ball worth on each rod? With saved games behind it: in your own games
    python fooseye.py cameras                                which cameras are there?
    python fooseye.py track 0                                the small tracking window, same as run.py

`stream` and `analyse` can be stopped with Ctrl+C at any time: a running match is saved first. Everything that `run.py` could do still works the same way:

    python run.py                                   live from the first camera
    python run.py match.mp4 --start 600 --seconds 120 --save out.mp4

Keys in that window: `q` quit, `p` pause, `c` find the table again, `r` show the rod statistics so far, `g` another goalie has taken over, `s` another shooter has taken over.

## Reports

`analyse` and `run.py` write these files to the folder `results`:

| File | What is in it |
|---|---|
| `..._match1.txt` | report of match 1: games, every rod, shots, passes, goals (also written the moment the match ends) |
| `..._match1_rods.png` | the same numbers as a picture, one card for each rod |
| `..._match1_goals.png` | where the goals went in, with the way of the ball |
| `..._rods.csv` | one line for each rod in each match and each game, for a spreadsheet |
| `..._summary.txt` / `.json` | all matches together, and the practice in between |
| `..._goalie_red_1.txt` / `.png` / `.json` | habits and scores of a goalie and what to shoot at, see "Reading the goalie" |
| `..._shooter_blue_1.txt` / `.png` / `.json` | where the shots of a 3-rod went, why they failed, and how well the shooter reads the goalie, see "Reading the shooter" |
| `..._shots.csv` | one line for every shot of the 3-rods: when, where, goal or why not, and which spot was the best at that moment |
| `..._possessions.npz` | where ball and defenders were in every possession of the 3-rods, so that all of this can be worked out again without the video (`foos.goalie.load`) |
| `..._events.csv` / `.json` | every shot, pass, goal, catch and stop (`.json` also has the way of the ball in metres) |

## Cameras

Nothing is made for one camera model. The program takes the picture size and speed it gets, turns the picture if the
table lies on its side, makes 4K smaller, and measures the time of every picture itself.

- **Place**: behind a goal, above, beside the table or at a corner. Both long red rails and at least seven rods must be visible.
  Behind a goal and rather high is best: that is what all test videos show.
- **Light and shutter** matter more than the model. A short shutter makes a hard shot a ball instead of a pale streak.
  If your camera allows it: `--exposure -7` on Windows (1/128 s).
- **Speed**: 60 pictures per second are better than 30. If the computer cannot follow every picture, the others
  are still kept and used for the close look at each shot.
- **Streams** are connected again by themselves when they break off.
- `--size 1280x720`, `--fps 60` and `--focus 20` ask the camera for something special. Usually none of them is needed.

## Match or practice?

The program divides the recording into practice and matches by adding up what speaks for each:

| For a match | For practice |
|---|---|
| a goal is marked on the counter | the counter is used, but nobody marks the goal |
| after a goal the ball goes to the 5-rod of the team that conceded | after a goal it is put down somewhere else |
| the counters are set back after a complete game, a white bead moves | the ball is put on the same 5-rod again and again |
| | the ball is put down by hand in the middle of play, or only one team has its hands on the rods |

**Ready** is how a match begins: for one second (`READY` in `foos/game.py`)

- the ball lies still at the centre figure of a 5-rod,
- it is the only ball on the field,
- at least three rods have a hand on them, and both teams have at least one. So somebody may still be drying his hands.

The screen then says "MATCH STARTING?". The same happens after every goal and now and then in practice, so this alone does not
decide it: it is added up with the points in the table above. The first marked goal usually settles it, and the start is then put
back to the right kick-off. If the ball is put on the same 5-rod once more within a minute and before any goal, that later
kick-off is the start (they shook hands and played about a little first). A kick-off without "ready" can still begin a match, but
needs more evidence.

Only the time from each kick-off to the last goal of that game counts in the statistics. A match is over

- when somebody has won three games,
- when a game ends with 6 or more points for one team (only a game to 7 and the deciding game go beyond 5),
- when the white beads are set back,
- when nobody has had a hand on the rods for 45 seconds after a finished game,
- or when nobody kicks off again for five minutes.

## What it says about a shot

**How the ball was hit** (`hit`), only for hits towards the opponent's goal

| Name | Meaning | How the program decides |
|---|---|---|
| straight | the ball lies still (or is only rocked under the toe) and is shot straight. On the 5-rod: every pass that goes straight | the ball moved less than about 2 cm in the last 0.35 s, and leaves within 10 degrees (5-rod: 6) |
| squared | the ball rolls sideways, and the figure cuts back so that it goes straight | the ball was rolling, and leaves within 10 degrees, or its place on the foot shows that the foot went past it to stop it |
| spray | the ball rolls sideways and is not cut back, so it leaves at a slight angle | it leaves to the side that it was rolling to |
| brush | flat side of the foot, and the sliding rod gives the angle | 5-rod: over 6 degrees, or over about 4 when the rod slides quickly. 2-rod: the rod slides faster than the ball did, and it leaves at more than about 4 degrees. Never on the 3-rod |
| chip | hit with the corner of the foot, goes diagonally | the ball sat more than about 12 mm beside the middle of the foot, or it leaves against its own roll |
| side | hit with the side of the figure | 3-rod: nearly sideways, or into the wall and off it |

These rules follow the answers of a player (Aslak) to 73 clips, which are in `tests/answers.json`.

A `?` behind the name means it was close to another type. `off_centre_mm` is the ball's place on the foot when it was hit.

**The style of the shot** (`style`): what the player does with the ball up to the hit

| Name | Meaning | How the program decides |
|---|---|---|
| (none) | shot from where the ball lay, by the figure that stood on it | it moved less than about 2 cm |
| pull, push | the figure moves the ball sideways, towards the player or away from him, and shoots it | more than about 2 cm since it lay still, same figure |
| pull-push, push-pull | a fake: pulled first, then quickly pushed the other way and shot, or the other way round | the ball goes at least 4.5 cm one way and, within 0.3 s, back the other way. The small rocking of a pinned ball does not count |
| pull kick, push kick | 3-rod: one quick pass to the figure next to it, which shoots at once | one change of figure within 0.6 s before the hit |
| tic-tac | several quick passes between figures of the rod, then the shot | two or more such changes, on the 5-rod one |
| slingshot | banged into the side wall and hit again as it comes back, so that it goes diagonally | the ball touched the wall at the rod and then goes forward at least twice as fast as before |
| stick wall | a pass from the 2-rod or 5-rod: played to the side wall, waited for there, and hit straight along it | hit at the wall after a change of figure, and it stays within 7 degrees |
| jump over | the ball lies still, but another figure of the same rod than the one at the ball comes over and shoots it | the ball did not move, the figure at it changed. Not on the 5-rod |
| bank | goes towards the goal by way of the side wall | the first thing it touches after the hit is the wall, and it just bounces off |

Pull, push and the kicks are not noted for the 5-rod, where the ball is always moved about.

**How it started** (`start`): `front pin` = the ball lay under the toe in front of the figure, `back pin` = behind it, `beside` = next to the foot.

**Wall or lane** (`lane`), only for passes from the 5-rod to the 3-rod: a wall pass arrives at the wall, where the outer figure of the
3-rod stands. Every other pass is a lane pass. A stick wall pass is counted in one of the two as well.

**When it was hit** (`hit_at`): before the hit the ball often still rolls sideways with the foot. After it, the ball goes
straight. The program follows that straight line backwards; where it meets the ball's way before the hit, and the foot, is the
hit. The white cross in the picture marks it, the light blue line is the roll before it (`roll`).

**How the handle was held** (`grip`), only for the right hand, so the 2-rod and the 3-rod

| Name | Meaning | During the shot |
|---|---|---|
| closed | like a hammer: the thumb is opposite the other fingers | the wrist turns, the fingers stay round the handle |
| open | the thumb lies along the other fingers or on top of the handle | the hand opens up and lets go of the handle |
| snake | the handle lies on the wrist | |

Snake is seen in the pictures before the shot. Open and closed look much alike there, so the program also uses the pictures
during the shot: does the handle come free, are thumb and fingers stretched out along the rod, or are they round the handle from
the front on? One shot is often blurred or hidden, and a player seldom changes between the two. So the shots of a rod are judged
together (`settle` in `foos/grip.py`), and the grip of an earlier shot can still change when more shots have been seen.
A plain fist among open hands stays closed.

**Where the goal went in** (`section`): 1 = post nearest to the attacking player (the side where his handles are),
3 = centre, 5 = far post. `entry_cm` is the distance from the centre. `via` lists what the ball touched on its way.
`entry_seen` says how it is known:

- `seen`: the ball was seen in the goal
- `followed`: the last clear trail was extended to the goal line
- `faint`: a very hard shot that left only a weak trace. Usually the right section, sometimes one beside it.

## Reading the goalie

`foos/goalie.py` looks at every time a 3-rod holds the ball and asks: which part of the goal is open, and what does this goalie do
again and again? Nothing is trained. It remembers where the defenders stood earlier and counts what happened next.

**Live** (switch "Open goal", in Live and in Analytics): five bars at the goal, one for each straight shot, and in front of them two
leaning ones for the chip from the outside back into the centre: from between 4 and 5, and from between 1 and 2. The fuller a bar, the more often it was open by the time a ball could get there, when it looked like this (green from 75 %).
It works from the first second: at first it shows what goalies usually do from such a position, and with every possession this goalie himself counts more (half after 12).
The bars are the mean of 0.2 s before and after, so they rise and sink instead of jumping. "Closed" or "open" at this very moment is not shown: that changed 20 to 30 times a second.
A new sheet starts by itself with a new match or when everybody has left the table. If two players swap places in between, press `g`
while the 3-rod has the ball.

**Report**, one for each goalie:

| Part | What it says |
|---|---|
| scores | goal coverage, hard to read, race, total, and whether the goalie adapts, see below |
| how often is each spot open | five spots, 1 = post nearest to the shooter ... 5 = far post, with the range that chance leaves |
| and when | the same for 0-3, 3-6, 6-9, 9-12 and 12-16 s. `*` = more than chance (the same possessions, started at random moments) |
| when the 2-rod changes its man | where the goalkeeper goes, what is open in the half second after it, what is seen just before it |
| does the goalie race | movement towards the shot in the first and second 0.13 s after the ball starts to run, compared with the usual movement. For a goalie who races: how long after the ball it starts |
| trap | a spot that stands open, but is closed when the ball gets there, because the goalie races |
| what to look for | the clearest signs that a spot will be open. Found in one half of the possessions, tried in the other half |
| how easy to read | open goals for a shooter who shoots anywhere / at the weakest spot / at the widest hole / knows the habits. Always on possessions that were not used for learning |

**Scores**: 0 to 100. 50 is the average of the 21 goalies measured so far, 15 points are one step by which goalies really differ
(`SCALE` in the file). With few possessions a score stays closer to 50, and the range behind it is wide. From 12 possessions on.

| Score | What is counted | How sure? (the same goalie in two halves, 1 = the same) |
|---|---|---|
| Goal coverage | share of the goal that is closed while the shooter waits. Spots count by how often they are shot at (20, 19, 17, 17, 27 % for 1 to 5), so posts weigh more | 0.91 |
| Hard to read | how much more open goal a shooter gets who knows the habits, compared with shooting anywhere. Less is better: the timing is more random | 0.87 |
| Race | how far goalkeeper and 2-rod are carried towards the shot 0.27 s after the ball starts to run, on top of the usual movement. Joins how often, how early and how fast | 0.72 |
| Total | how often the goal is closed for a shooter who knows this goalie | from the three others |
| Adaption | is a spot that lately got twice its share of the shots closed more? In points, with what luck alone gives. **Not a score yet**: over all goalies 0.0 points, luck gives up to 1.2 | cannot be told |

None of the scores goes together clearly with fewer goals yet (6 to 52 shots for each goalie, the shooters differ too).

How a spot is judged: a ball going straight in must pass the 2-rod and the goalkeeper without touching a foot. The ball gets there after
0.3 s from seeing the hole to starting (a player's estimate, `SEE` in the file), 0.075 s + 1.05 s per metre of sideways run (measured on 201 shots) and 0.02 / 0.045 s of flight. Against a goalie who clearly races,
every one of the earlier answers to a shot is played against every possible shot, and the share that leaves the spot open counts.

All graphs, one sheet for each of the 21 goalies and all numbers: **[analysis/goalie-analysis.md](analysis/goalie-analysis.md)**

![How often each spot is open, by seconds](analysis/pictures/g_open.png)

![Open goal for five kinds of shooters](analysis/pictures/g_habits.png)

![Movement towards the shot after the ball starts to run](analysis/pictures/g_race.png)

![Scores of all 21 goalies](analysis/pictures/g_scores.png)

What was measured (five videos, 868 possessions, 106 minutes, 21 goalies with enough material):

| What | Result |
|---|---|
| Goals that went through a line measured as open | 86 % of 198; the same lines at other moments 67 % |
| Goalkeeper hidden behind the near goal, found by the rubber stop on his rod | 95 % within 4 mm of the shirt, where both are seen |
| Open goal: shooting anywhere / weakest spot / widest hole seen / knowing the habits / and waiting for the best moments | 47 / 63 / 64 / 69 / 77 % |
| ... habits better than the widest hole | for 18 of 21 goalies |
| Does the forecast say which spot is open when a real shot is hit? | yes, but weakly: 0.62 (0.5 = chance, 1 = always), 600 shots |
| **Do shots at spots with a good forecast give more goals?** | **a little**: at the best of the five spots 65 of 125 (52 %), at the others 167 of 412 (41 %). Compared inside each shooter 13 points, by luck in about 1 of 100 cases. Not yet tried by a shooter who follows it |
| Goals in the first second after a change of man | 52 % against 41 %, but compared inside each goalie only +4 points, which can be chance |
| First 3 seconds of a possession | spots 2, 3 and 4 are 6 to 9 points more open than later; 18 of 21 goalies are more open on average |
| Movement towards the ball after the start of the run-up (490 shots) | nothing before 0.17 s, 6 mm after 0.2 s, 17 mm after 0.3 s |
| When do the 10 goalies who race start? | 0.12 to 0.22 s after the ball, together 0.15 s (0.14 to 0.17). About 0.03 s must be added, because the first 4 mm of the run are not seen. For most goalies the range is too wide to tell them apart: a clear racer needs about 8 shots, others more than 25 |

**What goalies usually do** (`foos/usual.npz`, `outlook` in `foos/goalie.py`): 16,000 moments out of the 868 possessions, with what was open next. Tried on every possession, with only
what was known before it, and other goalies only from other videos. Mean squared error (always saying the average: 0.24, smaller is better):

| Possessions of this goalie known | other goalies only | this goalie only | both (half and half after 12) |
|---|---|---|---|
| 0-2 | 0.230 | too little | 0.227 |
| 3-5 | 0.221 | 0.229 | 0.213 |
| 6-11 | 0.225 | 0.226 | 0.213 |
| 12-24 | 0.227 | 0.221 | 0.213 |
| 25-49 | 0.222 | 0.210 | 0.206 |
| 50 and more | 0.212 | 0.204 | 0.200 |

In the first 12 possessions, where the other goalies alone said 75 % or more, it was open 76 % of the time. In the five measured videos themselves the bars look a little better than they are, because these
goalies are in the file. To make it again with more videos: `python -c "from foos.goalie import gather; gather('analysis/possessions.npz')"`.

**Diagonal shots** (`DIAGONAL` in `foos/goalie.py`). The close look was run on all 562 shots of the 3-rods and gave a clear line for 389. 330 of these go on goal, or miss it
by less than 1.5 cm, and 53 of them are chips. Both 3-rods and both sides were laid on top of each other by mirroring. 49 of the 53 go from the outside towards the centre. 43 are hit at least 3.5 cm
beside the centre, and they go in here:

| Chips from the outside | Shots | Goals | Hit beside the centre | Angle |
|---|---|---|---|---|
| back into the centre (spot 3) | 14 | 7 | 6.9 cm | 14 degrees |
| past the centre, half on the other side | 17 | 14 | 6.3 cm | 16 degrees |
| to the post on the other side | 9 | 4 | 7.4 cm | 24 degrees |
| half on the same side | 3 | 3 | 9.4 cm | 11 degrees |

The program shows the first one, once from each side: hit 6.7 cm beside the centre, 12 degrees, in at the middle (Aslak's choice). On average it is open 43 % of the time. Where the program said 75 % or more
it was open 75 % of the time (straight: 83 %), but it says so in only 2 % of all moments (straight: 14 %), each time with only what was known before.
**Take the leaning bars as a weaker hint**: only 20 of 33 real diagonal goals went through a way that was measured as open (straight: 113 of 140), not clearly more than at other moments (54 %). All lines are in `analysis/shooters/lines.csv`.

Limits: scores and reports count only the five straight shots, no banks and no other angles. The bars at the goal say what is usual, a goalie who
notices will change it. In the 2019 video (low camera) the near goalkeeper is out of sight, and even the stop on his rod: no report there.
In these numbers it was decided from sleeves and gloves in the pictures who was defending; the program only knows matches and `g`.

## Reading the shooter

`foos/shooter.py` looks at the same possessions from the other side. After a video or a live session there is one report for each shooter
(from 5 possessions). A new sheet starts with a new match, when everybody has left, or with `s` while the 3-rod has the ball.

| Part | What it says |
|---|---|
| where do the shots go, and why do they fail | shots and goals for each of the five spots. A failed shot was *already closed* (0.3 s before the ball ran, when it was decided), *closed too soon* (by normal movement before the hit), or *the goalie got there* (open when the ball began to run) |
| does the shooter read the goalie | how much more often the chosen spots are open than shooting anywhere, by the habits of this goalie. Score as above, 50 = average of 15 shooters. Split into knowing the weak spots and choosing the moment |
| good chances | how long before the shot one spot was likely to be open (3 of 4 times), and how many shots took such a chance |
| learns / follows the goalie | first against second half of the shots; does the shooter go to spots that have just opened up |
| what can a goalie learn | time until the shot, where the run starts, favourite spot, repeated spots, how quick the run-up is |

All graphs, one sheet for each of the 15 shooters and all numbers: **[analysis/shooter-analysis.md](analysis/shooter-analysis.md)**

![Where the shots went, and why they failed](analysis/pictures/s_map.png)

![Reading the hole: 2 of 24 possible points](analysis/pictures/s_read.png)

![Waiting time of every shooter](analysis/pictures/s_wait.png)

![Goals by how good the chosen spot was](analysis/pictures/g_forecast.png)

What was measured (562 shots by 24 players, 247 goals; about 70 balls that only got away from the rod are not counted):

| What | Result |
|---|---|
| Goals at spot 1 / 2 / 3 / 4 / 5 | 44 / 41 / 51 / 34 / 49 %. These differences can be luck |
| Who stopped it | 2-rod 103, goalkeeper 138, beside the goal 15, cannot be told 59 |
| Why (241 stops that could be judged) | already closed 36 %, closed before the hit 35 %, the goalie got there 29 % |
| Reading the hole | the chosen spots are open 2 points more often than shooting anywhere, 24 were possible. Nearly all of it comes from the place, not from the moment |
| Good chances | 3.1 of the 7.3 s before a shot. 498 of 523 possessions had one, 63 shots took one |
| Reading that the goalie adapts | not seen. The goalies did not adapt clearly either. Goals in the first / second half of the shots at the same goalie: 42 / 46 % |
| Time until the shot | very personal (0.9 in two halves), 3.7 to 11 s. The clearest habit of all |
| Favourite spot | more than luck for 3 of 15 shooters |
| Open 0.3 s before the run-up / closed then | 44 / 44 % goals. Open / closed 0.1 s after the start: 52 / 38 % |

Limits: the spot of a stopped shot is known to about 1.5 cm, so neighbours can be mixed up. The reason of a single shot is often wrong
(a figure stood within 3 cm of the ball in 73 % of the stopped shots, 54 % would be luck). Only the totals are useful.

Everything from the five videos is kept in `analysis/`: the three documents with graphs, `balls.csv` (every ball: who had it, how long, where it went), a report, picture and `.json` for 21 goalies and 15 shooters, `goalies/scores.csv`,
`shooters/shooters.csv`, `shooters/shots.csv` and `possessions.npz` (868 possessions).

## What the rods earned

A goal is +1, a goal for the other team -1. How good is it to have the ball on each rod? `foos/value.py` counts where the ball goes from there
(goal, team mate, other team), and solves it backwards from the goals. The worth of a rod is the chance that its team makes the next goal minus the
chance that the other team does. Doubles, 50 games:

![What the ball is worth on each rod](analysis/pictures/v_table.png)

![Where the ball goes next](analysis/pictures/v_flow.png)

With that every rod gets points for a match, in goals: how much better or worse than an average rod with the same balls, **with the ball** and at
**stopping** the other team. All points together are 0, and the points of a team follow the goals. So they show where a match was won or lost.
"Luck" is what chance alone usually does; a `*` in the report means that it was probably more than luck.

![What every rod earned in one match](analysis/pictures/v_match.png)

Doubles and singles have their own numbers. The program sees which one it is: in doubles a team often holds all four rods at once. Only 7 singles
games were counted so far, so 100 balls of doubles are mixed in for each rod.

All tables, what is worth training, and every match: **[analysis/rod-value.md](analysis/rod-value.md)**

## How it works

0. **Pictures** (`foos/source.py`). Cameras, streams and files.
1. **Table** (`foos/table.py`). Finds the two red rails and the eight evenly spaced rods, and solves
   where the camera is in 3D. The green/wood edge at the far goal decides which rod is which.
   From then on everything is in metres on the table, whatever the camera position.
2. **Lamp** (`foos/tracker.py`). The rods' own shadows give the lamp position, so the program can
   predict the shadow and the lighting of every figure.
3. **Rods**. Both edges of the shirts give the sideways position. For the angle it computes how a figure
   would look at 60 different angles and picks the best match, using all figures of the rod together.
4. **Feet**. The figures are fixed to the rod, so each foot's small sideways error never changes. The program
   measures it whenever a foot is clearly visible and uses it from then on, also when a ball or hand is in the way.
   (The angles were checked too: figures on one rod differ by less than 1 degree, so they need no correction.)
5. **Pushed table** (`foos/follow.py`). Twice a second, some hundred spots on the rails and side strips are compared
   with the start. Small shifts are corrected when the ball is not rolling, a real push at once ("table moved").
6. **Ball**. Yellow, round, and exactly the size a ball has at that spot. A second ball on the table or in somebody's hand is
   followed beside it, so that the two are not mixed up when the right one is out of sight for a moment.
7. **A second look at every shot** (`foos/slowmo.py`, `foos/flight.py`). The last pictures are laid flat, as seen from
   above. A hard shot is a pale streak there. A rolling ball goes straight until something touches it, so the program
   looks for the fewest straight lines that explain all places, with corners only where a figure, wall or post was.
   Where a figure hides one side of the ball, only the free edge is used. `foos/moves.py` looks at the two seconds before:
   did the ball lie still, who stood at it, did it come from another figure?
8. **Hands** (`foos/tracker.py`, `foos/grip.py`). The sideways position tells where each handle is; the program looks
   for skin or a white glove there and measures how it lies around the handle.
9. **Counters** (`foos/beads.py`). Reads the point beads and the white game beads behind each goal.
10. **Game** (`foos/game.py`). Possession, passes, shots, saves, loose balls, goals and stops,
    using the definitions in the ITSF Standard Matchplay Rules 3.0.
11. **Match** (`foos/match.py`, `foos/phases.py`). The counters are the official score. Goals seen on the table are
    checked against them. A reset ends the game, a white bead means a game won, and white beads
    going back to the start mean a new match. If the players do not move the beads, the program
    notices after two goals and counts the goals it sees instead.
12. **Worth of the ball** (`foos/value.py`). Follows every ball from rod to rod, and gives each rod its points.
13. **Window, graphics and saved games** (`foos/app`). `engine.py` ties it together: it reads and tracks as fast as it can, keeps
    the last pictures, and shows them 1 second later with the graphics (`overlay.py`). `tape.py` records everything in pieces of
    4 seconds, `archive.py` cuts the games out, `review.py` finds the moments worth looking at, `server.py` and `web/` are the window.
    A goal is only certain when the ball is back in play, 5 to 18 seconds later. For the replay and the banner that is too late, so
    the close look at the shot also says early if it saw the ball go in. That early goal counts nowhere until the real one confirms it.

## How good is it? (measured December 2026)

| What | Result | Measured on |
|---|---|---|
| Finding the table from one picture | 60 of 60 | 4 camera setups, random moments |
| ... low camera (2019 stream) | 11 of 15 | the program combines several pictures there |
| Rod angle within 20 degrees | 116 of 130, never backwards | hand-checked pictures, no motion used |
| Sideways place of the feet | typical error 0.5 to 1.1 mm (before: 4 to 6 mm) | 1627 feet in 4 camera setups; a foot is 19 mm wide |
| Hand on the handle | 60 of 61 | hand-checked |
| Grip of a shot, judged with the other shots of the rod | 48 of 49: closed 25 of 26, open 12 of 12, snake 11 of 11 | shots named by a player, `tests/check_grip.py`. The rules for open hands were made with these shots, so this is too good |
| ... before those rules, on 19 of these shots that were new to the program | 12 of 19: 4 open hands wrong, 3 not seen | the fair number for the old rules |
| Grip from the pictures before the shot alone | 202 of 210 | 42 judged by a player, the others by eye |
| ... snake | 53 of 54, no false ones | same |
| ... open hand | 8 of 14 | same: one hand before the shot does not tell enough |
| **How the ball was hit, fair test** | 15 of 21 (71%) | 26 random clips not used for the rules, judged by a player who did not see the program's answer; he could not tell in the other 5. Two of the misses were "not a hit" at all |
| **Style of the shot or pass, fair test** | 14 of 17 | same clips; he could not tell in 9 |
| Hits and styles on the 47 clips that the rules were made from | 36 of 45 and 33 of 39 | clips that the program was least sure about; before the rules 19 and 23 |
| **Goals for the replay and banner, about 1 second after the shot** | 14 of 16, no false ones | 15 minutes of the 2015 final, which the rule was made with. The other 2 get no replay by themselves, but count as usual |
| Goals on video parts never used before | 37 of 37 | 90 minutes from 5 videos: every point on a readable counter was seen as a goal |
| Goals on the parts used for tuning | 46 of 46 | 85 minutes from 5 videos |
| Where the ball went in | clear trail 121, faint trace 26, unknown 11 | all 158 goals |
| ... clear trail, checked by eye | 16 of 16 | goals on parts never used before |
| ... faint trace against a clear trail | typically 0.4 cm off, 13 of 13 within one section's width (4 cm) | goals where both were possible |
| A whole final (2015, 46 minutes, practice before it) | match found from 5:34 (a person says 5:33), 5 games, 2 to 3, all 5 scores right; 41 of 42 goals seen, the other one taken from the counter | one video, also used while building this |
| The same final as a saved game | one file of 301 MB for 41 minutes, all 5 results right, opens in under a second | run with `analyse` |
| Goals after the last changes, compared with before | 15 of 15 again, and one more real one | December 2026 part, 10 minutes |
| Pushed table | a real push of 7 mm was corrected | 2025 video |
| Finding the table from other places (above, side, corner, crooked, 4K, phone) | 17 of 17 | drawn pictures, `tests/check_cameras.py` |
| Kinks in the way of the ball that nothing can explain | 7 of 442 fast hits (before: 122 of 408) | 8 video parts |
| Practice or match | see `tests/check_match.py` | 20 recordings |
| When does a match start? | 13 of 13, no false ones | 13 real starts in 4 videos (`tests/check_start.py`), right kick-off decided from the pictures. The rules were made with the same 13 |
| ... old rule / "ready" alone, the first one that comes | 8 of 13 / 9 of 13 | same. Wrong ones were 12 seconds to 2 minutes off, or not found |
| ... other times than 1 second | 0.6 to 1.5 s give the same result, 2 s is worse | same |
| Everybody gone for 45 s after a game | at 4 of 13 match ends, at none of about 30 breaks between games | 5 whole videos, one picture every 2 to 6 seconds |
| Worth of the ball, compared with simply counting who made the next goal | 3-rod +0.354 and +0.341, 5-rod +0.101 and +0.085, defence +0.034 and +0.088, all within the luck | 50 doubles games |
| Doubles or singles | 57 of 57 games | the same games that the rule was made with |

## Known limits

- **Speed is "at least"**. At 30 pictures per second a hard shot is only seen once or twice.
  Many webcams also repeat pictures (the 2026 December video has about 25 real ones per second).
- **Hits and styles**: fast 3-rod shots are the hardest. The foot moves 3 to 5 cm between two pictures, so squared and spray, or
  squared and chip, are easily mixed up. If the way of the ball right after the hit was not seen, there is no type at all.
  Slingshots and jump overs are rare: only a handful was seen in all test videos.
- **Open or closed hand** needs a few shots of the same rod. For the first shots of a player the answer is less sure, and right after
  two players have changed places it may be the grip of the other one. The rules are made from about ten players, from behind a goal.
- **A figure that only touches the ball while losing it** can be taken for a weak chip or spray.
- **Easy and hard catches** use simple limits that nobody has checked against a player's opinion yet.
- **Speed of the computer**: every picture is recorded, but only as many are measured as the computer can follow. Two slow cores
  manage about 20 a second. The window shows the number at the top. A video file is played at its real speed, so some pictures are only
  recorded there too; Settings, "Measure every picture of a video file", or the command `analyse` measures all of them.
- **Not tried yet** (December 2026): `FoosEye.bat` and the window on Windows itself, a real webcam in the window, a real YouTube or Facebook stream (only a stream made for the test), the virtual
  camera with OBS, and the video encoders of graphics cards. If one of these does not work, `python fooseye.py check` is the first thing to look at.
- The goal next to the camera is hidden. Goals there are concluded from the ball vanishing and the kick-off.
- If only one counter is in the picture, the other team's score comes from the goals seen.
- **Practice** is recognised from the kick-offs and the counters. Friends who play a real game without ever marking a goal are
  therefore shown as "practice (or play without counting)". The statistics are made for that part too.
- **Places of the camera**: finding the table was tested from all sides with drawn pictures, but every real video so far was
  taken from behind a goal. Reading figures and hands from the side is untested.
- Only the red and blue Bonzini with a yellow ball has been tested.

## Settings

`foos/bonzini_b90.json` describes the table. The distance between two rods (165 mm) was worked out from
the ball size and the cabinet length. If you measure your table and it differs, scale the other lengths too.

## Definitions used in the statistics

- **Shot**: the ball leaves a controlled possession towards the opponent's goal at more than 1.2 m/s
  (4 km/h) and its path ends in the goal. From the 3-rod, hard balls that miss the goal count as off target.
- **Pass**: the ball goes forward from one rod to another of the same team. A ball played back is not a pass.
- **Wait**: time from the ball entering the rod's reach until it leaves with the shot.
- **Hard catch**: the ball came in at more than 2 m/s, or was deflected less than half a second before.
  Everything else is an easy catch. Change this in `Game._controlled`.

## Check that a change did not break anything

The test pictures are in `FoosEye/samples`:

    python tests/check_value.py                                   what the rods earned: the counted table, the calculation, the points
    python tests/check_app.py                                     window, graphics, saved games, practice (needs no video)
    python tests/check_accuracy.py ../samples/testframes.tar      table, rod angles, feet
    python tests/check_grip.py ../samples/grips.tar               closed / open / snake
    python tests/check_cameras.py                                 the table seen from 17 places
    python tests/check_match.py                                   practice or match, 20 recordings
    python tests/check_start.py                                   when a match starts, 13 real starts
    python tests/check_goalie.py                                  habits of four goalies, from measured possessions
    python tests/check_shooter.py                                 shots of two shooters and why they failed, from measured possessions
