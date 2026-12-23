# rt75-usage

Shows your Claude usage on the screen of an Epomaker RT75 keyboard, from a Mac.

![The screen: session 20%, week 69%, with reset times](docs/screen.png)

The number in the corner is the hours left until the session resets. The bars show how much you have
used, and their colour shows where you are heading if you carry on at the same rate:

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

The job runs from this folder, so run `./install` again if you move it. `./uninstall` removes the job.

If the log says the keyboard can't be opened, allow access under System Settings > Privacy &
Security > Input Monitoring.

## Update interval and flash wear

Every upload writes to the keyboard's flash memory, which wears out. The job runs every minute, but
only sends when something on the screen would change, and at most every 10 minutes. A bar turning red
or a limit resetting is sent at once.

To change the interval, create `~/.config/rt75-usage/config.toml`:

```toml
interval_minutes = 10   # 5 or more
```

Worst case, if something changes at every opportunity:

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

## Credits

The USB protocol was worked out by
[ramarivera/epomaker-driver-linux](https://github.com/ramarivera/epomaker-driver-linux) and
[Fasad1987/epomaker-screen](https://github.com/Fasad1987/epomaker-screen). Not affiliated with
Epomaker or Anthropic.
