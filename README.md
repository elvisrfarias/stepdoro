# Stepdoro

**English** · [Português](README.pt-BR.md)

A calm focus timer for Linux, designed for adults with ADHD. You set how many hours you want to
study or work each day, and Stepdoro counts them, one block at a time.

![Home screen with today's goal, the week and the calendar of days](docs/en/home.png)

The app is in **English and Brazilian Portuguese**. It follows your computer's language, and you
can change it in Settings > Appearance.

## Why another pomodoro app?

Many focus apps ask you to plan a lot before you start. Stepdoro has no task list: your tasks
stay where you already keep them. It focuses on the parts that are often hard with ADHD:

- **Starting.** Stuck? "I can't get started" helps you pick an action that takes 2 minutes or
  less.
- **Staying.** During a block, the screen shows only the clock. An idea popped up? Write it down
  and go back.
- **Coming back.** After 3 or more days away, the app offers a smaller goal, just for that day.

It uses ideas from cognitive behavioral therapy (CBT). It works offline, with no account and no
ads.

> Stepdoro has not been tested in clinical studies. It does not diagnose anything and does not
> replace therapy or medication.

## How it works

1. In **Change goals**, choose the hours for each weekday. 0 is a day off.
2. On the top card, write what you will focus on (optional), pick a block length and click
   **Start**.
3. Focus. Move the mouse or press a key to show the buttons: pause, 5 more minutes, notes, stop.
4. At the end, say whether it worked, see how much is left for the day and take a break.

Only focused time counts; pauses do not. If a block runs past midnight, each day gets its share.
Progress is saved every minute, so little is lost if the computer shuts down.

| During a block | End of a block |
| --- | --- |
| ![Only the clock, with the buttons visible](docs/en/focus.png) | ![Goal reached, with points and streak](docs/en/done.png) |

*Goals and days in the screenshots are examples.*

## Features

**Motivation** (points, streaks and achievements can be turned off)

- **Points and levels:** 1 point per minute of focus, 20 for starting the day (from 2 minutes)
  and 50 for reaching the goal.
- **Streaks that forgive:** days off do not break a streak, and a shield covers a missed day. You
  start with one and earn another every 5 goals reached, up to 2.
- **Achievements** for hours, goals and streaks, and a different cheer at the end of each block.
- **10 more minutes** when you are in the flow, without counting another pomodoro.

**Support**

- **Reminder to start:** one time for each weekday, even with the app closed, with a "just 5
  minutes" button.
- **"If… then…" plan:** decide in advance what to do when a distraction comes.
- **App blocking:** asks the apps you choose to close during focus. It warns you 5 seconds before
  and never forces them to close.

**Looking back**

- A calendar of your days, and the current week at a glance.
- Focus and rest by day, week or month, and the hours when you focus the most.

![Summary by period, with a chart by week and another by hour of the day](docs/en/summary.png)

**Your way:** white or black theme, ten colors, three text sizes, four clock styles, and your own
block lengths and sounds.

| Achievements | Settings | Black theme |
| --- | --- | --- |
| ![List of achievements with progress](docs/en/achievements.png) | ![Settings with language, theme, color, text and clock](docs/en/settings.png) | ![Home screen on a black background](docs/en/black.png) |

## Install

### Flatpak: most distributions

For 64-bit Intel or AMD computers with [Flatpak](https://flatpak.org/setup/). Download
`stepdoro.flatpak` from the
[latest release](https://github.com/elvisrfarias/stepdoro/releases/latest) and run, in the folder
where you saved it:

    flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
    flatpak install --user ./stepdoro.flatpak

The first install also downloads the GNOME runtime, which is large. To update, download and
install the new version.

So far the package has only been tested on Ubuntu 26.04. If you try another distribution, please
[tell us how it went](https://github.com/elvisrfarias/stepdoro/issues).

### From source: all features

Needs Python 3, PyGObject, GTK 4 and libadwaita 1.8 or newer. On Ubuntu 26.04:

    sudo apt install git python3-gi gir1.2-gtk-4.0 gir1.2-adw-1
    git clone https://github.com/elvisrfarias/stepdoro.git
    cd stepdoro
    ./instalar.sh              # adds it to your app menu, no sudo
    ./instalar.sh --remover    # removes it from the menu; your data stays

The menu entry points to this folder. If you move it, run `./instalar.sh` again.

### Which one?

| | Flatpak | From source |
| --- | --- | --- |
| Timer, goals, history, backup | Yes | Yes |
| App blocking | No | Yes |
| Reminder with the app closed | No | Yes, with systemd |
| Open when you log in | No | Yes |

Flatpak isolates the app from the rest of the system, which is why these features are missing.

## Shortcuts

| Key | Action |
| --- | --- |
| `Ctrl+Enter` | Start the block |
| `Ctrl+P` | Pause or resume |
| `Ctrl+R` | Summary by period |
| `F11` | Full screen (`Esc` leaves) |
| `Ctrl+,` | Settings |
| `Ctrl+W` | Close |

## Your data

Everything stays on your computer. Stepdoro sends nothing over the internet.

- From source: `~/.local/share/stepdoro/dados.json`
- Flatpak: `~/.var/app/io.github.stepdoro.Stepdoro/data/stepdoro/dados.json`

In Settings > Your data you can export and restore a backup. The file has
no password: anyone who opens it can read your notes.

## Contributing

Bug reports and ideas are welcome in
[Issues](https://github.com/elvisrfarias/stepdoro/issues), in English or Portuguese. For bugs,
include your distribution and how you installed the app.

To run it without installing, and to run the tests:

    python3 -m stepdoro
    python3 -m unittest discover tests

| Folder | Contents |
| --- | --- |
| `stepdoro/` | The app |
| `flatpak/` | The Flatpak recipe |
| `tests/` | Tests, which GitHub runs on every push |
| `data/` | The icon and the script that generates the sounds |
| `docs/` | Images used on this page |

Code comments and commit messages are in Portuguese. To add a language, copy `stepdoro/en.py`,
translate the values and add it to `LANGUAGES` in `stepdoro/i18n.py` and to the language options
in `stepdoro/core.py` and `stepdoro/prefs.py`. The tests point out any text left untranslated in
English.

## License

Copyright (C) 2026 Elvis Farias. Distributed under the [GPL-3.0](LICENSE): you may use, study,
change and share it, as long as the versions you distribute keep the same license and make the
source code available. There is no warranty.
