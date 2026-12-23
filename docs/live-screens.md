# A feature idea for Epomaker: custom live screens

My RT75 shows how much of my Claude AI usage I have left, right on the keyboard. The bars change colour
depending on whether I'm on pace to hit the limit: green is fine, red means slow down.

![An RT75 keyboard with Claude usage on its screen](keyboard.jpg)

It's a [small open-source script for Mac](../README.md) that I built with Claude Code.

## The catch

The only way I found to change what's on the screen is to upload a whole new animation. That:

- takes about 12 seconds
- only works over USB
- writes to the keyboard's flash memory every time, which wears it out

So I normally update it every 10 minutes at most.

## The idea

The keyboard already draws its own live time and battery page. **What if we could make our own pages like
that?**

![Upload a layout once, send only the values, and the screen updates at once](feature-idea.png)

1. **Upload a layout once:** a background plus text, bars and icons linked to numbered placeholders.
2. **Send just the values** from the computer, over USB, Bluetooth or 2.4 GHz.
3. **The screen updates right away,** with the values kept in memory and nothing written to flash.

Two things would make it even better: letting the computer choose which page is shown, and publishing the
protocol so the community can build on it.

Even a smaller step would help a lot: a way to display an image without saving it to flash.

## What people could build

![Mock-ups: AI usage, next meeting, build status and smart home](example-screens.png)

The first screen works today. The others are mock-ups.

## What would you put on yours?

Would you use this? [Open an issue](https://github.com/oskarhagberg/rt75-usage/issues) and tell me what
you'd show on your keyboard.

This is a suggestion from an RT75 owner. It is not an Epomaker project or an announced feature.
