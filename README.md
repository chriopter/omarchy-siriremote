# omarchy-siriremote

![Siri Remote buttons and what they do in Omarchy](preview.png)

The Apple Siri Remote (3rd generation, USB-C) as a couch controller for [Omarchy](https://omarchy.org): the touch surface moves the mouse, the Siri button dictates through the remote's own microphone with Hex, and the ring navigates [herdr](https://herdr.dev). A bar widget shows connection and battery and tunes the touch surface.

## Install

```sh
omarchy plugin add https://github.com/chriopter/omarchy-siriremote --enable
~/.config/omarchy/plugins/chriopter.siriremote/bin/setup
```

The first line adds the bar widget, the second the driver: udev rules, pairing (hold **Back + Volume Up** when asked) and the systemd user service `siri-remote.service`. The widget's *Set up* button runs the same script.

At the end `bin/setup` offers to set a 15 ms Bluetooth LE connection interval for all devices with `bin/fast-link` (edits `/etc/bluetooth/main.conf`, restarts bluetooth). At the default 30–50 ms the remote cannot send its voice as fast as you speak, so dictation falls behind by a second or more, and touch is less smooth.

Needs BlueZ, PipeWire, libopus and Python 3; Hex (with its CLI on PATH), herdr and Hyprland. First-time pairing also needs `python-dbus` and `python-gobject`.

## Buttons

| Button | Action |
| --- | --- |
| Touch surface, press | Mouse, left click |
| Ring ← → ↑ ↓ | Navigation based on the focused window (see below) |
| TV | Enter |
| Back | Escape; twice in OpenCode, a browser or herdr: the ring moves the text cursor, Back is Backspace, TV sends and switches back |
| Power | Next workspace; held: settings menu |
| Siri, held | Dictation with Hex; during a [Klicker](https://github.com/chriopter/klicker) call it talks to the call |
| Siri, twice | Opens or closes the list of sessions of Klicker |
| Play/Pause | Pause or play; twice: next track |
| Volume, Mute | Media keys |

| Focused application | Ring ← / → | Ring ↑ / ↓ |
| --- | --- | --- |
| Browser (e.g. Chrome, Chromium, Firefox, Brave) | Previous / next tab | Page up / down |
| OpenCode Desktop (including Rune) | Previous / next unread session | Previous / next session |
| klicker | Open / close the session list | Choose a session; the centre calls it |
| herdr | Neighbouring pane; at the edge, previous / next tab | Neighbouring pane; at the edge, previous / next workspace |
| Other apps | Left / right arrow | Up / down arrow |

The settings menu opens in the middle of the screen: display scaling, speaker and voice input. ↑ ↓ choose, ← → change, Back closes.

## Bar widget

Click the widget for its card: connection, battery, radio interval, and sliders for speed, acceleration, fine control, thumb-roll filter, smoothing and landing. *Search* looks for the remote again after the driver stopped searching (it does after two minutes, so the remote can sleep). *Restart*, *Logs* and *Reset* are always there.

## Remove

```sh
~/.config/omarchy/plugins/chriopter.siriremote/bin/remove   # --unpair also forgets the remote
omarchy plugin remove chriopter.siriremote
```

`bin/remove` stops the driver, deletes its service, udev rules and settings, and undoes `bin/fast-link`.

## Development

```sh
ln -s "$PWD" ~/.config/omarchy/plugins/chriopter.siriremote
omarchy plugin enable chriopter.siriremote
bin/setup    # driver
bin/dev      # driver in the foreground instead of the service
bin/update   # pull and restart the driver
```

Behind a symlinked plugin folder the shell does not reload on its own: run `omarchy restart shell` after changing `plugin/`. How pairing, touch, voice and the menu work: [docs/how-it-works.md](docs/how-it-works.md).

MIT licensed. Not affiliated with Apple; Siri and Apple TV are trademarks of Apple Inc.
