# rt75-usage

Shows your Claude usage on the screen of an Epomaker RT75 keyboard, from a Mac.

![An RT75 keyboard with Claude usage on its screen](docs/keyboard.jpg)

The bars show how much of your session and weekly limits you have used. Under each is when it resets,
and for the session also how many hours are left. The colour shows where you are heading if you carry
on at the same rate:

<img src="docs/screen.png" width="240" alt="The picture as sent: session 20% in green, week 69% in orange">

| Projected usage at the reset | Colour |
|---|---|
| under 75% | green |
| 75% to under 90% | yellow |
| 90% to under 100% | orange |
| 100% or more | red |

## You need

- An **Epomaker RT75 connected by USB**. The screen can't be updated over Bluetooth or 2.4 GHz.
- The **Claude Usage** Mac app with its Claude Code statusline turned on. It writes the numbers to
  `~/.claude/.statusline-usage-cache`, which is the only thing this script reads. The script never
  sees your login and makes no network calls.
- [uv](https://docs.astral.sh/uv/)

## Install

**The first upload replaces any custom animation on the keyboard. It can't be read back, so keep the
original file if you want it.**

```sh
git clone https://github.com/oskarhagberg/rt75-usage.git
cd rt75-usage
./install
```

Then make it the default page: go to it with **Fn + PgUp / PgDn** and press **Fn + End**.

The job runs from this folder, so run `./install` again if you move it. Don't put it in Documents,
Desktop or Downloads: macOS may stop background jobs from reading those. `./uninstall` removes the job.

## If nothing happens

- **The log is empty:** no RT75 was found. Check that it is connected by USB cable.
- **The keyboard can't be opened:** allow access under System Settings > Privacy & Security > Input
  Monitoring.
- **The screen says "not updated":** the Claude Usage app hasn't written new numbers for over an hour.

## Update interval and flash wear

Every upload writes to the keyboard's flash memory, which wears out. The job runs every minute, but
only sends when something on the screen would change, and normally at most every 10 minutes. A bar
turning red or a limit resetting doesn't wait for that, but two uploads are always at least 5 minutes
apart. If uploads fail, the script waits longer each time, up to an hour.

To change the interval, create `~/.config/rt75-usage/config.toml`:

```toml
interval_minutes = 10   # 5 or more
```

If something changes at every opportunity, not counting the few early updates:

| Interval | 8 hours a day | 24 hours a day |
|---|---|---|
| 5 min | 2.9 years | 1.0 year |
| 10 min | 5.7 years | 1.9 years |
| 15 min | 8.6 years | 2.9 years |

This assumes 100,000 writes, a common figure for this type of memory. It has not been measured on an
RT75.

## Useful commands

```sh
.venv/bin/python run.py --preview screen.png   # draw the picture, send nothing
.venv/bin/python run.py --force                # send again, at most every 5 minutes
tail ~/.local/state/rt75-usage/log             # what was sent, and any errors
uv run pytest                                  # tests; they never touch a keyboard
```

## Safety

Tested on one RT75 with firmware 1.06. Before each upload the script checks that the keyboard really
is an RT75, because other Epomaker models share its USB ID. It only knows three commands: identify,
prepare a picture and send pixels. This is an unofficial project; use it at your own risk.

## Making it better

Most of the limits above come from having to upload a whole picture for every update. Here is
[an idea for how Epomaker could fix that](docs/live-screens.md).

## Credits

The USB protocol was worked out by
[ramarivera/epomaker-driver-linux](https://github.com/ramarivera/epomaker-driver-linux) and
[Fasad1987/epomaker-screen](https://github.com/Fasad1987/epomaker-screen). Not affiliated with
Epomaker or Anthropic.
