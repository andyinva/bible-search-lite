# Release Notes - Bible Search Lite v1.1.7

**Release Date:** December 18, 2026

Help > New Features inside the program describes each of these in detail.

## What's New

### Compare search
- A second search button, **Compare**, shows each King James verse once,
  with the different wording of the other translations under it and how
  many translations use each wording
- Click **[+ more]** or **[details]** to open the full list with the
  translation codes
- A verse is found even when only another translation uses your word
- Routine old and modern English differences (thee/you, hath/has and so
  on) are hidden so the real differences stand out; a setting shows them

### Ask AI
- The **Ask** button puts questions to Claude, an AI model, about the
  verses in Window 2, with follow-up questions back and forth
- Answers appear on the **Ask AI** page of Window 1, apart from the
  program's messages
- Needs your own API key from platform.claude.com (gear button,
  Ask AI Settings); each question is charged to that account

### Selection bar
- Check a verse in Window 2, 3 or 4 and a bar appears at the bottom of
  that window with **Copy**, **Export**, **Acquire**, **Select All** and
  **Clear All**
- Nothing is locked while boxes are checked; the old blinking reminder
  is gone, and the Copy and Export buttons moved from Window 1 to the bar

### New ways to search
- Verse runs and lists: **Ezk 7:15 - 20**, **Ezk 7:15, 16**, whole
  chapters **Ezk 7** or **Dan 11:\***
- A plus sign means AND: **new + spirit**
- **Word Window**: finds all your search words within a set number of
  words (up to 99), even when they run on into the next verse
- "war" OR "wars" now finds verses with either word
- Press **Enter** in the search box to search

### Other improvements
- **Settings > Create Desktop Icon** places a start icon on the desktop
- How many results load at a time can be raised in Settings
- Help has a New Features window and updated help for every window

## Updates now come from releases
- **File > Check for Updates** and the installers now take the program
  from the latest published release, not from work in progress on the
  main branch
- The updater checks every file before installing, keeps the previous
  files in `update_backup/`, and puts them back if anything fails

## Upgrade Notes
- **Updating from v1.1.6 with File > Check for Updates:** the v1.1.6
  updater replaces only `bible_search_lite.py`. The first time v1.1.7
  starts after such an update it notices that its other files are still
  from v1.1.6, fetches them from this release, keeps the old copies in
  `update_backup/`, and restarts by itself. This needs an internet
  connection once. If it cannot connect, reinstall with `setup.py`
  (Linux) or `setup_win11.py` (Windows)
- **The Bible database has not changed.** The installers still download
  it from release v1.1.6 (the public copy with 33 translations), so this
  release has no database files attached
