"""The FoosEye program around the tracker: pictures in, pictures out, a window to control it, and saved games.

  settings   what the user has chosen, kept in a file
  inputs     cameras, files and links (YouTube, Facebook, any stream)
  view       the table and one moment on it, as plain numbers: all that the drawing and the saved games need
  overlay    everything that is drawn on the picture that goes out
  video      writing video with ffmpeg
  tape       the running recording, from which games are cut
  archive    one saved game (.foos): writing, reading, taking it apart again
  engine     runs it all: reads, tracks, shows with a small delay, replays goals
  numbers    statistics for the screen
  review     what is worth looking at after a game, for both teams
  server     the window talks to this
"""
