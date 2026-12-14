# Calendar frame art

Public pictures for the e-paper calendar frame. **Never put calendar data or routes here: it is all public.**

## Add a picture
1. Put the image (PNG/JPG/WebP) in `art_src/`. Black line work on a pale background reproduces best.
2. Add a line to `art.csv`: `file,title,description,fit`. Keep the description under about 90
   characters. `fit` is `contain` (default) or `cover`.
3. Run `python calendar/build.py` (needs `pip install pillow`), then commit and push.

Or just push the image and `art.csv`: `.github/workflows/calendar-art.yml` runs the build for you.

Delete the three `sample-*` pictures once you have your own. They are code-drawn placeholders.
