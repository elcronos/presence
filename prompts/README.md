# Prompts

Claude built this project from these prompts. A person wrote the brief and the directions; the critic prompts were developed during the work. You can paste them into any coding agent that has a shell and can look at images.

| Order | Prompt | Who gets it |
|---|---|---|
| 1 | [Brief](1-brief.md), or the [original in full](1-brief-full.md) | The builder |
| 2 | [Directions](2-directions.md) | The builder, as problems appear |
| 3 | [Blind critic](3-critic.md) | A new agent every round, with no access to the code |
| 4 | [Why do real photos look real?](4-why-real.md) | A new agent, once progress slows |
| 5 | [Evolution video](5-evolution-video.md) | The builder, at the end |

The original brief asks for a playable, interactive experience. It was changed to a rendered film part of the way through, which is why the short brief describes a film.

## Run the loop

1. Fix a set of views, about ten, and never change them.
2. Render them. Mix in at least two real photos at the same size, give every file a neutral name and shuffle.
3. Give a **new** critic only that folder and the critic prompt.
4. Check the real photos first. If they score below 9, the critic isn't reliable: discard the round.
5. Pass the critic's reasons to the builder. Fix the scene before the camera look.
6. Render the same views again, and give a new critic the old and new versions together.
7. Keep the change only if the new version wins. Repeat.

## Use it on something else

Swap the subject and the real examples. The loop needs three things: real examples that everyone agrees are good, a critic who doesn't know which are yours, and reasons instead of only a number.

```text
Build [the thing]. Work in rounds. In each round:
1. Make the same [ten] samples as last time.
2. Mix them with real examples of [the thing], shuffled, under neutral names.
3. Start a new reviewer who sees only that folder. Ask for a score from 0 to 10
   for how real each one is, and for the evidence: where, and what.
4. Discard the round if the real examples score below 9.
5. Turn the reviewer's five worst reasons into changes.
6. Compare old and new with another new reviewer. Keep only what wins.
Report the scores as they are, including rounds that got worse.
Stop when [the score] is reached, or when three rounds bring no gain.
```

## What we learned

- **Scores from different critics differ by up to two points.** Only compare versions that one critic saw together.
- **Ask real photos why they look real.** Fixing what was missing helped more than fixing what looked wrong.
- **The builder is a poor judge.** Claude preferred a scanned olive tree. Five blind critics did not, and it was dropped.
- **Small fixes stop helping.** When a round gains 0.1, change something big.
- **Watch the video yourself.** Critics who see stills can't notice things that move when they shouldn't.
