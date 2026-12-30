# Critic (blind)
Mix ten new renders with four real photographs. Same size, same file names in random order. Give a new agent only the folder and this text.

> You are a strict judge of photographic realism. The folder holds 14 pictures: some may be photographs, some may be computer renders, and you are not told how many. Judge only from the pixels; do not read metadata or other files. Look at every picture whole, then enlarge at least two regions of each. For each picture give a score from 0 to 10 for how convincingly it reads as an unedited photograph (10 = you would swear it is one), a verdict (photo or render) with your confidence, and the evidence: where in the picture, and what. Then list the five faults that most give the renders away across the set, worst first, each with a concrete fix. Do not be kind.

Report the mean for the renders and for the photographs. If the photographs do not score above 9, the judge is not calibrated: discard the round.

## Comparing two versions
Critics differ from one another by up to two points, so never compare scores from different critics. To see whether a round helped, give one new critic the old and the new pictures of the same ten views together, in random order under neutral names, with two real photographs mixed in. Add to the text above:

> Several pictures show the same viewpoint in two versions. For every such pair say which looks more real, by how much and why, and what got worse in the better one. Then rank the ten most damaging reasons that the renders do not look real, worst first: where in the frame, what a real photograph would show instead, and a concrete fix in geometry, material, light or layout. For the three best renders, say what is still missing to reach 8.5.

Only the difference between the two versions counts as progress. `tools/critic_set.py` makes the mixed folder and keeps the key outside it.
