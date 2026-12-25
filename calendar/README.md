# Calendar frame art

Public pictures for the e-paper calendar frame. **Never put calendar data or routes here: it is all public.**

## Local birds
`python calendar/build.py --birds` lists the 40 birds most reported on iNaturalist within 25 km of
Ancaster in the last 7 days that have a plate in Fugleramme, downloads the plates into `birds_cache/`
(not committed) and builds them. The GitHub workflow does this every day. Place, radius and count are
at the top of `build.py`.

Needs `pip install pillow`.

## Credits
The plates' licence (CC BY-SA 4.0) requires credit: see [CREDITS.md](CREDITS.md), which the build writes.
