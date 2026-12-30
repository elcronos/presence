# Contributing

**Tell us what gives it away.** Open an issue with the second in the film and where in the picture you noticed it. One precise sentence is enough: "0:21, the big branch has no knots."

**Send a change.** Please show that it helps:

1. Render the same views before and after with `film/make.sh still SECOND`.
2. Mix them with real photos using `tools/critic_set.py`.
3. Give the folder and [the critic prompt](prompts/3-critic.md) to a new AI critic, or to people who haven't seen the project.
4. Put the pictures and the scores in the pull request, even if the scores went down.

**Rules**

- Only use assets that are CC0, or CC BY with credit, and add them to [CREDITS.md](CREDITS.md).
- Don't invent scores or measurements.
- Python is formatted with `black -l 110`, C++ with `clang-format`, and JavaScript with `prettier`. The settings are in the repository.
