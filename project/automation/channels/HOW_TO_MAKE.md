# How to make a video for an added channel

For every AI that works in this folder. `channels/xname/CHANNEL.md` says what the channel is like: its voice, look, length, times and rules. This page only says how a video gets from an idea to the shelf. No channel is a copy of another one.

Run every command from the project folder. `python` is the normal Python of the computer.

## The same for every look

1. **Number:** `python automation/channels/shelf.py next xname` gives the next free one, for example `xname-004`. Below it is called ID.
2. **Idea:** one sentence somebody would tell a friend. The first sentence of the video already shows the odd or exciting thing. Not an idea another channel here has used.
3. **Words:** `channels/xname/spoken/ID.txt`, one sentence per line, the way the profile's voice talks. Spoken, about 190 to 230 words a minute for a lively voice and 140 to 170 for a calm one. The length has to fit the profile. The last line is the call to action from the profile, or one that fits the story.
4. **Card:** `channels/xname/stories/ID.json`:

```json
{
 "title": "Up to 100 letters, best under 60",
 "description": "Two or three sentences. No < or >.",
 "caption": "For Instagram. Leave it out to use the description",
 "tiktok": "For TikTok. Leave it out to use the Instagram text",
 "question": "What would you have done?",
 "first_comment": "Our own first comment, with an easy question",
 "poll": null,
 "kind": "short"
}
```

`question` appears at the end as a comment bubble. `poll` is null, or two words people vote with, like `["STAY", "GO"]`: then the first comment has to ask for exactly these two words. Hashtags come from the profile by themselves.

5. **Check:** `python automation/channels/shelf.py check ID` has to say READY.
6. **Film:** see below. When `videos/final/ID/ID.mp4` exists, the Studio finds it, gives it the next free time of the channel, and either waits for the owner's "Looks good" or uploads it. Never upload anything yourself.
7. **Cover (Shorts) or thumbnail (long videos), if you can make a good one:** `videos/final/ID/ID_cover.jpg`, 1080 by 1920, or `ID_thumbnail.jpg`, 1280 by 720. A strong moment of the film. The important part stays in the upper two thirds.

## Look "town3d": 3D people and places

Everything after the words happens by itself: voice, word times, pictures, captions, music, sounds.

1. Read `automation/town3d/GUIDE.md` and the text at the top of `automation/town3d/quick.py`.
2. Write `automation/town3d/episodes/xname_004.py` with `quick.py`: one line per picture, 25 to 50 pictures, a new one every 1 to 2.5 seconds. `example_001.py` in the same folder shows how. The channel gets its own people (`WHO.update(...)`), its own rooms (`room(...)`) and its own colours, as the profile says. Two channels must never look like the same town. The file ends with `finish("ID", "playful 1, tender 9", "ding 3.word")`.
3. `python automation/town3d/qlint.py xname_004` until it says fine.
4. `"C:/Studio/tools/blender/blender.exe" -b --factory-startup -P automation/town3d/play.py -- xname_004 dry` has to say `crashes: none`.
5. Small pictures of every scene: the same command with `sheet FOLDER` in place of `dry`. Look at all of them. A face turned away, somebody inside a wall, a thing in front of the face: fix it.
6. `python automation/channels/shelf.py make ID xname_004` puts it on the work lists. The first time, the voice of the channel is made from its description. The Studio shows how far it is, on the page Work.
7. When the film is there, look at it: `C:/Studio/tools/img-venv/Scripts/python.exe automation/town3d/sheet.py ID` writes one picture of every scene into `reports/town/`. Then `python automation/film_checks/check.py ID` measures sound, length and words.

## Look "own": made somewhere else

`python automation/channels/shelf.py add xname "C:/path/film.mp4" "Title"` copies the film to the shelf and gives it a number. Then fill in its card as above.

## Never

- Real people, brands, clubs, games, songs or characters of others. A voice is always invented.
- The owner's name, address or anything that shows who the owner is.
- Passwords, codes and keys: they are the owner's, on their own pages.
- The same story on two channels.
- Anything that costs money.
- Work on the graphics card while the owner plays: the work programs stop by themselves, so always go through them.
