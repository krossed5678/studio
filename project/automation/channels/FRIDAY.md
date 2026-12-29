# The Friday review of an added channel

Two weeks of videos are made ahead, never more. Every Friday the numbers decide what the next ones are like. The goal is better videos, not more of them. Work alone, ask the owner nothing about stories or style.

`PY` = `C:/Studio/tools/yt-venv/Scripts/python.exe`. Run everything from the project folder.

1. **Numbers.** `$PY automation/weekly/numbers_.py` writes `analytics/weekly/DATE_numbers.md`: YouTube, Instagram and TikTok on one table, views at the same age, how long people stay. `$PY automation/weekly/numbers_.py --comments` prints what other people wrote. Read all of it, never write names down.
2. **Did last week's change work?** Read the newest file in `channels/xname/reviews/` first.
3. **Compare fairly.** Same age, same platform, same length. Nothing younger than 24 hours, long videos only after 28 days or 1,000 impressions. Under 100 views on a platform says nothing. Our own comments never count. One hit is luck until a second one follows, so say how many videos stand behind every sentence.
4. **Look at the best three and the weakest three.** The first three seconds without sound: can a stranger tell what is odd here? In which second does it happen, and where do people leave?
5. **Decide on one to three changes**, the biggest first. Each says what we saw, with the number, what we change, and how we'll know next Friday that it worked.
6. **Make them count.** Rewrite the first sentences of the stories that wait. Write new ones for what works. If the channel itself should change (length, times, tone), don't change the profile: write the suggestion down for the owner.
7. **Fill up the two weeks:** `python automation/channels/shelf.py` says how many places are free. Make that many, the way `automation/channels/HOW_TO_MAKE.md` says.
8. **Write it down:** `channels/xname/reviews/DATE.md`, short and in plain words: what did well, what didn't and why, what changes now, what we don't know yet, what only the owner can do.
