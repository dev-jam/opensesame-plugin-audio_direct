"""
This file is part of opensesame-plugin-audio_direct.

Copyright (C) 2017-2026 Bob Rosbag <mail@bobrosbag.nl> and contributors

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program.  If not, see <https://www.gnu.org/licenses/>.

SPDX-License-Identifier: GPL-3.0-or-later

Key presses for the background items under Windows.

The OpenSesame keyboard (pygame, pyglet) can't be read from a thread under
Windows, so the background items read the key state directly with
GetAsyncKeyState() of user32. This doesn't use the event queue of the
backend: a key press is also seen when the experiment window doesn't have
the focus, and it stays in the event queue for later keyboard items.
"""

__author__ = "Bob Rosbag"
__license__ = "GPL-3.0-or-later"

import ctypes

from libopensesame.exceptions import OSException

# High bit of GetAsyncKeyState(): the key is down
KEY_DOWN = 0x8000
# Low bit: the key went down since the previous call, also when it is up
# again. Another program that calls it can take this away, so it only adds
# to the high bit.
WAS_PRESSED = 0x0001

# OpenSesame key names to Windows virtual-key codes
VIRTUAL_KEYS = {
    'space': 0x20, 'return': 0x0D, 'tab': 0x09, 'backspace': 0x08,
    'left': 0x25, 'up': 0x26, 'right': 0x27, 'down': 0x28,
    'insert': 0x2D, 'delete': 0x2E, 'home': 0x24, 'end': 0x23,
    'pageup': 0x21, 'pagedown': 0x22,
}
VIRTUAL_KEYS.update({chr(c): ord(chr(c).upper()) for c in range(ord('a'), ord('z') + 1)})
VIRTUAL_KEYS.update({str(d): 0x30 + d for d in range(10)})
VIRTUAL_KEYS.update({f'f{n}': 0x6F + n for n in range(1, 13)})


class WinKeyboard:
    """Reports a key when it goes down, for the keys of a key list."""

    def __init__(self, clock, keylist):
        unknown = [key for key in keylist if key.lower() not in VIRTUAL_KEYS]
        if unknown:
            raise OSException(
                f'Key(s) {", ".join(unknown)} not supported for the background items '
                f'under Windows\n\nSupported keys: a-z, 0-9, f1-f12, '
                f'{", ".join(k for k in VIRTUAL_KEYS if len(k) > 1 and not k[1:].isdigit())}')
        self.clock = clock
        self.keylist = list(keylist)
        self._user32 = ctypes.windll.user32
        self._down = {}

    def _state(self, key):
        """Returns whether the key is down, and whether it was pressed since
        the previous call.
        """
        state = self._user32.GetAsyncKeyState(VIRTUAL_KEYS[key.lower()])
        return bool(state & KEY_DOWN), bool(state & WAS_PRESSED)

    def start(self):
        """Keys that are down now are not reported until they go up again."""
        self._down = {key: self._state(key)[0] for key in self.keylist}

    def stop(self):
        pass

    def get_key(self):
        """Returns (key, time) of the first key that went down since the
        last call, or (None, time).
        """
        pressed = None
        for key in self.keylist:
            down, was_pressed = self._state(key)
            # A key that was down may have been pressed by its auto-repeat
            if (down or was_pressed) and not self._down.get(key, False) and pressed is None:
                pressed = key
            self._down[key] = down
        return pressed, self.clock.time()
