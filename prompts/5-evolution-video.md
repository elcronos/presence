# The evolution video

Use this once there are several versions of the same view.

> Make a vertical video of about 85 seconds for LinkedIn that shows how this scene came to look the way it does.
>
> 1. Open on the most realistic moment of the walk, and stop on one view.
> 2. On that view, move a slider from the final render to materials, to solid shapes, to triangles, so that people understand it is a render.
> 3. Show the first version of the same view with its score and what the critic said, word for word.
> 4. Go through the later versions, each with its score and one short quote.
> 5. Show the scores of all versions as a line, with the score of the real photos above it.
> 6. End with the whole walk, uncut.
>
> Keep a dark bar under the picture throughout: "This is a 3D rendering. Not filmed, and not AI-generated video."
>
> Rules: use one critic panel that has seen every version together, with real photos mixed in. Never edit a quote. Never compare scores from different critics.

`film/story/cut.py` makes the video from `film/story/story-final.json`. Put a finished film at `film/out/film.mp4` first.

```sh
.venv/bin/python film/story/cut.py film/story/story-final.json evolution.mp4 /tmp/stills
```
