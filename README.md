# Studio

A program for Windows that runs small video channels from one page: it plans the videos, records invented voices, draws 3D films, uploads to YouTube, posts on Instagram and TikTok, writes the first comment, counts votes and shows how everything does.

![The page Channels](docs/channels.png)

## What it does

- **One calendar for all channels.** Every video with its state: written, recorded, drawn, scheduled, out.
- **Every channel is its own.** You describe it in your own words to Claude, Codex or Antigravity. The answer becomes a profile: promise, audience, look, voice, length, posting times, rules. Every program and every AI works by that profile.
- **Films without a camera.** A story as text becomes an invented voice, 3D pictures from Blender, captions word by word, music and sounds, all on your own computer.
- **Posting by itself.** YouTube through its official API, Instagram through Buffer, TikTok through Zernio. By default nothing goes up before you press "Looks good".
- **Two weeks ahead, then a review.** Every Friday the numbers of all platforms decide what the next videos are like.

It is made to cost nothing: free plans, no card, and keys that are billed by use are never handed to the AI programs.

## What you need

- Windows 10 or 11 and about 60 GB of free space
- Best an NVIDIA graphics card with 8 GB. Without one, posting works the same, but voices and pictures take many times longer
- Your own accounts on YouTube, Instagram and TikTok, made before you start
- A free Google Cloud project for the YouTube Data API, free accounts at Buffer and Zernio
- Claude, Codex or Antigravity with a plan you already have

## Install

1. Press **Code**, then **Download ZIP**, and unpack it.
2. Double-click `Install Studio.bat`. It shows what it is going to get, and starts when you press Enter.
3. The Studio opens in your browser after a few minutes. The rest goes on in the black window.
4. On the page **Channels**, type a name, connect the accounts and say what the channel is about.

If something stops, start the same file again. It goes on where it was.

## Where things are

| Folder | What is in it |
|---|---|
| `project/automation/dashboard` | The Studio: the page and the program behind it |
| `project/automation/channels` | Channels, profiles, the talk with an AI, the schedule, and the guide for making a video |
| `project/automation/town3d` | The 3D kit for Blender: people, places, faces, camera, movement, sounds |
| `project/automation/youtube`, `instagram`, `tiktok` | Uploading, posting, comments, numbers |
| `project/automation/weekly` | All numbers on one table for the Friday review |

Everything about your channels stays on your computer. Keys and sign-ins lie in `tools/secrets`, outside the project folder.

## Good to know

- Tested on one computer with Windows 11 and an NVIDIA RTX 4060.
- Google ends the sign-in of a private project after seven days, so you sign in again once a week.
- The free plans hold three accounts at Buffer and two at Zernio.
- Never let two computers post for the same channel, or videos go up twice.
- The people in the films are invented and so are the voices. Please keep it that way: no real people, no brands, no characters of others.
- There is no licence yet, so all rights stay with the author.
