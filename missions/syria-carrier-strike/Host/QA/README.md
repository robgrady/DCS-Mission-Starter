# Uzi 1 · Offline checks for v0.6.1

Run `python3 Host/QA/verify.py` from the mission directory with Python 3.9+ and LuaJIT. It checks the pinned missions, controller and test files, replays 39 base checks, 50 scenario checks, three additional pacing checks and 20 simulated multiplayer checks, and compares 19 event logs and tracks.

[Archive and audio checks](audit.txt) · [Document checks](doccheck.txt) · [Studio runs](browser-runs.json) · [Guard playback](guard-playback.json) · [Multiplayer simulation](mpcheck.txt)

The simulation uses scripted world events. Verify the actual cockpit, deck and radio behavior using the [flight-test card](../Flight-Test.md).
