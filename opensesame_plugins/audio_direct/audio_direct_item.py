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

Shared code of the Audio Direct items.

The item types are, for each kind (play or record), audio_direct_<kind>_init,
audio_direct_<kind> (in the foreground, or with the setting
run_in_background in a thread) and audio_direct_<kind>_control, whose
setting action (wait, stop, pause or resume) controls that thread.

The items share their state on the experiment, as
experiment.audio_direct_<kind>_<name>.
Inline scripts may use these attributes: keep their names and types.

- Set by the init item: device (None in dummy mode), dummy_mode and verbose
  ('yes'/'no'), module, bitdepth, samplewidth, samplerate, channels,
  period_size, data_size, period_time, period_time_exact, buffer_size,
  periods and buffer_time; module_list, device_dict and
  device_selected_dict (devices per module, for the GUI), device_index_dict
  and device_host_api_dict (the library's index and the host API of each
  device in device_dict) and host_api_dict (the host APIs of
  SoundDevice); locked and thread_running (0/1); silence_frames (play: the
  frames of silence that the play items write after a sound and at a
  pause, WASAPI exclusive mode only, else 0); read_packets (record: True in
  WASAPI exclusive mode, else False: read packets instead of periods);
  packet_buffer_size (buffer_size_actual below); init_item (name and
  prepare round of the init item that was prepared last).
- Set by a background item: thread, thread_item (the item, as it was when
  the thread started), thread_error (exception of the thread, or None),
  continue and execute_pause (0/1), pause_resume_key (the
  pause/resume keys as entered); the record item also sets infinite (1 when
  it records without end: infinite duration and no stop key, else 0).
- start, stop, wait, pause and resume: True when a background item (start)
  or a control item with that action has been prepared, so that the items
  can check that the others exist.
- While a background thread runs (from its start until a control item waits
  for or stops it, or the end of the experiment), the timing protection of
  background_timing.py, with the holder audio_direct_<kind>; its
  shared state, experiment.background_timing_holders, _saved_switch_interval
  and _sleep, is described there.

Variables for the log file (experiment.var), also for inline scripts:
- Set by the init item: audio_direct_<kind>_<name> with name module,
  device_name, period_size, period_time, period_time_exact, periods,
  buffer_size (period size times the number of periods), buffer_time,
  bitdepth, samplewidth, samplerate and channels (_set_var() in
  audio_direct_init_item.py);
  also soundcard (e.g. 'MOTU M2' or 'Realtek ALC1220'; 'unknown' when it
  can't be found, 'dummy mode' in dummy mode), period_size_actual and
  buffer_size_actual (frames that the sound card or WASAPI uses; 'unknown'
  when the system doesn't report it, 'dummy mode' in dummy mode) and
  bitdepth_actual (the same for the bit depth); for
  SoundDevice also portaudio_latency (ms, as PortAudio reports
  it) and host_api (of the opened device, e.g. 'Windows WASAPI'); 'dummy
  mode' in dummy mode; for SoundDevice also wasapi_exclusive ('yes' when
  exclusive mode is used, else 'no').
- Set by the play and record items: time_<item name>, the onset of the
  sound or the recording (OpenSesame's own variable, as a sketchpad sets it
  after its flip), and time_end_<item name>, its end.
- Also, as audio_direct_<kind>_<name>_<item name> (_log()): key_presses and
  key_timestamps (keys and times separated by ';'); play: underruns,
  record: overruns, the number of buffer underruns or overruns
  (PyAlsaAudio, and record in WASAPI exclusive mode), 'unknown' (other
  SoundDevice) or 'dummy mode'; play: wav_duration and wait_to_finish
  (ms).
In the background these are 'NA' until the thread sets them; the onset is
set before the next item starts. In dummy mode time_end and
wait_to_finish stay 'NA'.
"""

__author__ = "Bob Rosbag"
__license__ = "GPL-3.0-or-later"

import copy
import os
import threading
import time

from libopensesame.item import Item
from libopensesame.item_stack import item_stack_singleton
from libopensesame.exceptions import OSException
from libopensesame.oslogging import oslogger
from openexp.keyboard import Keyboard

from .background_keyboard import background_keyboard
from .background_timing import end_background_timing, start_background_timing
from .win_keyboard import WinKeyboard

PYALSAAUDIO = 'PyAlsaAudio (Linux only)'
SOUNDDEVICE = 'SoundDevice (PortAudio)'
# Host API of PyAlsaAudio, which uses ALSA directly
ALSA = 'ALSA'
WASAPI = 'Windows WASAPI'

# Debug tool: 1 prints the time of every period at the end, 2 prints it
# right away
TIMESTAMP = 0
# Seconds between two checks of a paused playback or recording
PAUSE_POLL_TIME = 0.001
# Seconds between two checks whether the thread that an item waits for can
# still end
WAIT_CHECK_TIME = 0.1
# ms that a key check waits for a key during playback or recording
KEY_TIMEOUT = 1
# Seconds before the end of a wait in a thread from which it busy-waits: time.sleep() can end later than asked (Linux: about 0.1 ms;
# Windows with Python 3.10: in steps of the timer resolution, 1 ms or more)
SLEEP_MARGIN = 0.002
# Settings of the control items
ACTIONS = 'wait', 'stop', 'pause', 'resume'


class AudioDirectItem(Item):
    """Base class of all items."""

    # 'play' or 'record'
    kind = None

    @property
    def _title(self):
        return 'Play' if self.kind == 'play' else 'Record'

    @property
    def _activity(self):
        return 'playback' if self.kind == 'play' else 'recording'

    def _get(self, name, *default):
        return getattr(self.experiment, f'audio_direct_{self.kind}_{name}', *default)

    def _set(self, name, value):
        setattr(self.experiment, f'audio_direct_{self.kind}_{name}', value)

    def _check_init(self):
        if not hasattr(self.experiment, f'audio_direct_{self.kind}_device'):
            raise OSException(f'`audio_direct_{self.kind}_init` item is missing')

    def _check_start(self):
        if not self._get('start', False):
            raise OSException(f'No `audio_direct_{self.kind}` item runs in the background')

    def _current_prepare_round(self):
        """The items in whose prepare phase this prepare happens, with their
        count, which each prepare raises: two prepares of this item that
        share one came before either of them ran.
        """
        return frozenset((name, self.experiment.items[name].count)
                         for name, phase in item_stack_singleton[:]
                         if phase == 'prepare' and name != self.name
                         and name in self.experiment.items)

    def _show_message(self, message):
        oslogger.debug(message)
        if self.verbose == 'yes':
            print(message)

    def _check_thread_ends(self, hint):
        """Raises when the thread that the main thread waits for can't end:
        during the wait, only its duration or its keys can end or resume it.
        """
        running = self._get('thread_item', None)
        if running is None or self._get('continue') != 1:
            return
        if self.kind == 'record' and not running.duration_check and not running._allowed_responses_stop:
            reason = 'its duration is infinite and it has no stop key'
        elif running.paused and self._get('execute_pause') == 1 and \
                not running.duration_check and not running._keylist:
            # Both: the thread sees a resume signal a moment later, and a
            # pause signal during the last periods of a sound not at all
            reason = 'it is paused, and it has no duration, stop key or pause/resume key'
        else:
            return
        raise OSException(f'`{self.name}` would wait forever for `{running.name}`, which still runs '
                          f'in the background: {reason}. {hint}')

    def _join_thread(self):
        self._get('thread').join()
        self._set('thread_running', 0)
        end_background_timing(self.experiment, f'audio_direct_{self.kind}')
        error = self._get('thread_error')
        if error is not None:
            self._set('thread_error', None)
            if isinstance(error, OSException):
                raise error
            raise OSException(
                f'Background audio {self._activity} failed\n\nMessage: {error}') from error

    def _log(self, name, value):
        """Sets a variable of this item for the log file."""
        self.experiment.var.set(f'audio_direct_{self.kind}_{name}_{self.name}', value)

    def _set_xruns(self, value):
        """Logs the buffer underruns (play) or overruns (record) of this
        item: a number (PyAlsaAudio, and a recording in WASAPI exclusive
        mode), 'unknown' (other SoundDevice) or 'dummy mode'. PortAudio's
        reports can't be counted per item: WASAPI doesn't report them for
        blocking streams, and ALSA reports them one write late, also those
        of the idle stream between two sounds.
        """
        self._log('underruns' if self.kind == 'play' else 'overruns', value)

    def _set_item_end(self, value=None):
        self.experiment.var.set(f'time_end_{self.name}', self.clock.time() if value is None else value)


class AudioDirectControlItem(AudioDirectItem):
    """Base class of the control items: waits for, stops, pauses or resumes
    the thread of a background item.
    """

    def reset(self):
        self.var.action = 'wait'

    def prepare(self):
        super().prepare()
        self._check_init()
        self.action = self.var.action
        if self.action not in ACTIONS:
            raise OSException(f'Action should be {", ".join(ACTIONS[:-1])} or {ACTIONS[-1]}, not {self.action}')
        self.dummy_mode = self._get('dummy_mode')
        self.verbose = self._get('verbose')
        self._set(self.action, True)

    def run(self):
        self._check_start()
        if self.action in ('pause', 'resume'):
            self._check_pause_resume()
        if self.action == 'wait':
            self._check_wait_ends()
        self.set_item_onset()

        if self.dummy_mode == 'no':
            if not self._get('thread_running'):
                raise OSException(
                    f'`{self.name}` has nothing to {self._verb}: no `audio_direct_{self.kind}` '
                    f'item was started in the background before it')
            self._control()
        else:
            self._show_message(f'Dummy mode enabled, NOT {"playing" if self.kind == "play" else "recording"} audio')

    @property
    def _verb(self):
        return 'wait for' if self.action == 'wait' else self.action

    def _control(self):
        if self.action in ('pause', 'resume'):
            self._show_message(f'Sending {self.action} signal')
            self._set('execute_pause', int(self.action == 'pause'))
            return
        if self.action == 'stop':
            self._show_message('Sending stop signal')
            self._set('continue', 0)
        else:
            thread = self._get('thread')
            while thread.is_alive():
                self._check_thread_ends(
                    f'Before it, resume or stop the {self._activity} with an `audio_direct_{self.kind}_control` item')
                thread.join(WAIT_CHECK_TIME)
        self._join_thread()

    def _check_wait_ends(self):
        # Also in dummy mode. An inline script may have stopped the recording
        # (continue = 0) before this item.
        if self._get('infinite', 0) and self._get('continue', 1) == 1:
            raise OSException(
                f'`{self.name}` would wait forever: the duration of the background '
                f'{self._activity} is infinite and it has no stop key. '
                f'Use a stop key, or set Action to stop')

    def _check_pause_resume(self):
        other = 'resume' if self.action == 'pause' else 'pause'
        if not self._get('pause_resume_key') and not self._get(other):
            raise OSException(f'`{self.name}` needs a pause/resume key, or an '
                              f'`audio_direct_{self.kind}_control` item with Action {other}')


class AudioDirectStreamItem(AudioDirectItem):
    """Base class of the play and record items."""

    # The setting run_in_background: play or record in a thread
    background = False
    # ms between two checks whether another playback or recording has ended
    lock_poll_time = 1
    # True while the playback or recording is paused
    paused = False
    # False when the audio that was queued at the last pause was not kept,
    # but played or dropped
    queue_kept = False

    def _init_var(self):
        self.dummy_mode = self._get('dummy_mode')
        self.verbose = self._get('verbose')
        self.module = self._get('module')
        if self.dummy_mode == 'no':
            self.device = self._get('device')
        self.buffer_size = self._get('buffer_size')
        self.periods = self._get('periods')
        self.period_size = self._get('period_size')
        self.period_time_exact = self._get('period_time_exact')
        self.period_time = self._get('period_time')
        self.data_size = self._get('data_size')
        self.bitdepth = self._get('bitdepth')
        self.samplewidth = self._get('samplewidth')
        self.samplerate = self._get('samplerate')
        self.channels = self._get('channels')

    def _init_background(self):
        run_in_background = self.var.run_in_background
        if run_in_background not in ('yes', 'no'):
            raise OSException(f'Run in the background should be yes or no, not {run_in_background}')
        self.background = run_in_background == 'yes'

    def _init_keys(self):
        self.pause_resume = self.var.pause_resume
        self.stop = self.var.stop
        if self.background:
            self._set('start', True)
            # When the control item comes in the next cycle of a loop, this
            # item is prepared while the thread of its last run plays or
            # records: the signals and the logged keys are still of that run.
            # The next thread that starts resets them.
            if not self._get('thread_running', 0):
                self._set('pause_resume_key', self.pause_resume)
                self._set('continue', 1)
                self._set('execute_pause', 0)
            # Not reset when already set: these items may have been prepared
            # before this one (e.g. after a later background item, or outside a loop)
            for action in ACTIONS:
                if not self._get(action, False):
                    self._set(action, False)
        if not self._get('thread_running', 0):
            self._reset_key_log()

        self.kb = Keyboard(self.experiment, timeout=KEY_TIMEOUT)
        pause_resume_keys = self._parse_keys(self.pause_resume, 'Pause/resume')
        stop_keys = self._parse_keys(self.stop, 'Stop')
        self._keylist = pause_resume_keys + stop_keys
        self._allowed_responses_pause_resume = self._add_synonyms(pause_resume_keys)
        self._allowed_responses_stop = self._add_synonyms(stop_keys)
        # What the thread reads its keys with
        self._thread_keyboard = None
        if self.background and self._keylist:
            if os.name == 'nt':
                # The keyboard can't be read in a thread under Windows
                self._thread_keyboard = WinKeyboard(self.clock, self._keylist)
            else:
                self._thread_keyboard = background_keyboard(
                    self.clock, self._allowed_responses_pause_resume + self._allowed_responses_stop, self.kb)

    def _reset_key_log(self):
        self._key_presses = ''
        self._key_timestamps = ''
        self._log('key_presses', '')
        self._log('key_timestamps', '')

    def _parse_keys(self, keys, label):
        if keys == '':
            return []
        allowed = [key.strip() for key in str(keys).split(';') if key.strip() != '']
        if not allowed:
            raise OSException(f'{label} keys should be a semicolon-separated list of keys, e.g. a;b;c')
        self._show_message(f"allowed {label.lower()} keys set to {allowed}")
        return allowed

    def _add_synonyms(self, keys):
        """Returns the keys with their synonyms (e.g. 'A' for 'a'), which
        get_key() also accepts and returns.
        """
        return keys + [synonym for key in keys for synonym in self.kb.synonyms(key) if synonym is not None]

    def _check_ram_cache(self, label):
        self.ram_cache = self.var.ram_cache
        if self.ram_cache not in ('yes', 'no'):
            raise OSException(f'{label} should be yes or no, not {self.ram_cache}')

    def _check_stop_wait(self):
        if not self._get('stop') and not self._get('wait'):
            raise OSException(f'`{self.name}` runs in the background, so it needs an '
                              f'`audio_direct_{self.kind}_control` item with Action wait or stop after it')

    def _wait_until_unlocked(self):
        # Not clock.sleep(): the legacy backend's pygame.time.delay() holds
        # up the thread that is playing or recording
        while self._get('locked'):
            self._check_thread_ends(
                f'Before it, stop the {self._activity} with an `audio_direct_{self.kind}_control` item')
            time.sleep(self.lock_poll_time / 1000)

    def _start_keys(self):
        # Here, not in the prepare phase: a linked copy runs twice after it
        self._flags = {'continue': 1, 'execute_pause': 0}
        if self._keylist and not isinstance(self._thread_keyboard, WinKeyboard):
            self.kb.flush()

    # In the foreground the item keeps the stop and pause signals itself, in
    # the background on the experiment, where the control items can change
    # them.
    def _flag(self, name):
        if self.background:
            return self._get(name)
        return self._flags[name]

    def _set_flag(self, name, value):
        if self.background:
            self._set(name, value)
        else:
            self._flags[name] = value

    def _start_thread(self, target, args):
        if self._get('thread_running'):
            # The previous thread was not joined by a control item (it
            # has ended, the device is unlocked): raise its error
            self._join_thread()
        self._clear_log_variables()
        self._started = threading.Event()
        # On a copy: this item can be prepared for its next run while the
        # thread runs (see _init_keys())
        thread_item = copy.copy(self)
        thread = threading.Thread(target=thread_item._run_thread, args=(target,) + args)
        self._set('thread', thread)
        self._set('thread_item', thread_item)
        self._set('locked', 1)
        self._set('thread_error', None)
        self._set('continue', 1)
        self._set('execute_pause', 0)
        self._set('thread_running', 1)
        # The thread needs the GIL to write or read in time and to take its
        # timestamps: see background_timing.py
        start_background_timing(self.experiment, f'audio_direct_{self.kind}')
        if self._thread_keyboard is not None:
            self._thread_keyboard.start()
        thread.start()
        # The next item starts only when the thread has written the first
        # period (play) or is about to read it (record): so the main thread
        # can't keep it from starting
        self._started.wait()

    def _clear_log_variables(self):
        """Until the thread sets them, a logger would log the values of the
        previous cycle, and leave out variables that don't exist when it
        first runs.
        """
        self.set_item_onset('NA')
        self._set_item_end('NA')
        self._set_xruns('NA')
        if self.kind == 'play':
            self._log('wait_to_finish', 'NA')

    def _set_started(self):
        """Lets the next item start (in the background only)."""
        if self.background:
            self._started.set()

    def _run_thread(self, target, *args):
        # An exception in a thread is only printed: store it, the control
        # item raises it
        try:
            getattr(self, target)(*args)
        except Exception as e:
            self._show_message(f'Error in background {self._activity}: {e}')
            # Not when the experiment is ending: the display (and with it the
            # keyboard) is closed before the cleanup stops this thread
            if self.experiment.running:
                self._set('thread_error', e)
        finally:
            if self._thread_keyboard is not None:
                self._thread_keyboard.stop()
            # Also after an error before the start
            self._set_started()
            # Only here, at the very end: a next item starts its thread
            # as soon as it sees the unlock
            self._show_message('Unlocking thread')
            self._set('locked', 0)

    def _sleep(self, ms):
        # The cut at the duration after a late resume can ask for a negative
        # time; whether every backend's clock.sleep() accepts that is not known
        if ms <= 0:
            return
        if self.background:
            # clock.sleep() needs pyglet.app in the thread under Windows
            target_time = time.perf_counter() + (ms / 1000.0)
            while True:
                rest = target_time - time.perf_counter()
                if rest <= 0:
                    break
                if rest > SLEEP_MARGIN:
                    time.sleep(rest - SLEEP_MARGIN)
        else:
            self.clock.sleep(ms)

    def _wait_while_paused(self, stream, drop_on_duration=False):
        """Waits until resumed or stopped; returns the pause duration (ms).

        With drop_on_duration (playback), a pause that lasts until the
        duration stops the playback without resuming it: ALSA drops the
        queued audio (self.dropped).
        """
        self._show_message(f'Paused audio {self._activity}')
        pause_start_time = self.clock.time()
        self.queue_kept = False
        if self.module == PYALSAAUDIO:
            self._pause_alsa(stream)
        elif self.kind == 'play':
            self._write_silence(stream)
        self.paused = True
        while self._paused():
            if self._keylist:
                # get_key() with a timeout busy-waits (legacy backend)
                self._check_keys(timeout=0)
            time.sleep(PAUSE_POLL_TIME)
            if self.duration_check:
                if self._check_duration():
                    break
        self.paused = False
        if drop_on_duration and self.duration_exceeded:
            if self.module == PYALSAAUDIO:
                stream.drop()
                self.dropped = True
            self._show_message(f'Stopped paused audio {self._activity}')
        else:
            if self.queue_kept:
                stream.pause(False)
            self._show_message(f'Resumed audio {self._activity}')
        return self.clock.time() - pause_start_time

    def _pause_alsa(self, stream):
        """Pauses the stream, or stops it when the device can't pause (e.g.
        some sound servers): the queued periods of a sound are then played
        first. The next write or read starts it again.
        """
        import alsaaudio
        try:
            stream.pause(True)
            self.queue_kept = True
        except alsaaudio.ALSAAudioError as e:
            self._show_message(f'The audio device can\'t pause ({e}): the stream is stopped instead')
            if self.kind == 'play':
                stream.drain()
            else:
                stream.drop()

    def _write_silence(self, stream):
        """Fills the buffer of a WASAPI exclusive stream with silence, which
        the sound card plays again until new data comes in (see
        silence_frames in the init item); does nothing otherwise.
        """
        frames = self._get('silence_frames', 0)
        if frames:
            self._show_message(f'Writing {frames} frames of silence')
            # 8 bit wave data is unsigned: silence is 0x80
            stream.write((b'\x80' if self.samplewidth == 1 else b'\x00') * (frames * self.samplewidth * self.channels))

    def _paused(self):
        return self._flag('execute_pause') == 1 and self._flag('continue') == 1

    def _check_keys(self, timeout=KEY_TIMEOUT):
        # Pass the key list on every call: the psycho backend adds 'escape'
        # to a stored key list each time get_key() is called
        if self._thread_keyboard is not None:
            key1, time1 = self._thread_keyboard.get_key()
        else:
            # No flush() afterwards: it would discard a key pressed after
            # get_key() looked at the queue
            key1, time1 = self.kb.get_key(keylist=self._keylist, timeout=timeout)
        if key1 in self._allowed_responses_stop:
            self._show_message('Detected key press for stopping audio')
            self._log_keys(key1, str(time1))
            self._set_flag('continue', 0)
        if key1 in self._allowed_responses_pause_resume:
            self._log_keys(key1, str(time1))
            if self._flag('execute_pause') == 0:
                self._show_message(f'Detected key press for pausing audio {self._activity}')
                self._set_flag('execute_pause', 1)
            elif self._flag('execute_pause') == 1:
                self._show_message(f'Detected key press for resuming audio {self._activity}')
                self._set_flag('execute_pause', 0)

    def _log_keys(self, key1, time1):
        self._key_presses += f'{key1};'
        self._key_timestamps += f'{time1};'
        self._log('key_presses', self._key_presses)
        self._log('key_timestamps', self._key_timestamps)

    def _check_duration(self):
        if self.clock.time() - self.start_time >= self.duration:
            self._show_message(f'Stopping audio {self._activity}, duration exceeded')
            self.duration_exceeded = True
            return True
        else:
            return False
