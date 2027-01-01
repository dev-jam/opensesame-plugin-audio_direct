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
"""

__author__ = "Bob Rosbag"
__license__ = "GPL-3.0-or-later"

import os
import time
import wave

from libopensesame.exceptions import OSException
from libopensesame.oslogging import oslogger

from ..audio_direct_item import AudioDirectStreamItem, PYALSAAUDIO, SOUNDDEVICE, TIMESTAMP
from ..qt_mode_icon import QtModeIcon

# Seconds between two looks for a packet of a WASAPI exclusive stream
PACKET_POLL_TIME = .001
# Seconds without a packet after which the recording ends with an error
PACKET_TIMEOUT = 5


class AudioDirectRecord(AudioDirectStreamItem):
    """Records a wave file, in the foreground or in the background."""

    kind = 'record'
    lock_poll_time = 10
    # True from a prepare until the run that uses its file; a prepare that
    # no run followed (e.g. run if false in a loop) is replaced by the next
    _prepared = False
    # _current_prepare_round() of that prepare
    _prepare_round = frozenset()

    def reset(self):
        self.var.filename = ''
        self.var.file_exists_action = 'yes'
        self.var.duration = 'infinite'
        self.var.delay_stop = 0
        self.var.pause_resume = ''
        self.var.stop = ''
        self.var.run_in_background = 'no'
        self.var.ram_cache = 'no'

    def prepare(self):
        super().prepare()
        self._check_init()
        # A sequence prepares all its items before it runs them: a record
        # item that is in it twice (a linked copy) would record both times
        # into the file of its second prepare
        if self._prepared and self._prepare_round & self._current_prepare_round():
            self._raise_used_twice()
        self._init_var()
        self._init_background()
        self.file_exists_action = self.var.file_exists_action
        if self.file_exists_action not in ('yes', 'no'):
            raise OSException(f'Do not overwrite existing files should be yes or no, not {self.file_exists_action}')
        self.filename = self._build_output_file()
        self._check_ram_cache('Cache to RAM')
        self._init_keys()

        if self.var.duration == 'infinite':
            # In the background a control item can stop it
            if not self.background and not self._allowed_responses_stop:
                raise OSException(
                    'If duration is set to infinite then setting a stop key is mandatory')
            self.duration_check = False
            self.duration = self.var.duration
        elif isinstance(self.var.duration, int) and self.var.duration >= 1:
            self.duration_check = True
            self.duration = self.var.duration
            if self.duration < self.period_time:
                raise OSException(
                    'Duration should be larger than period duration')
        else:
            raise OSException(
                f'Duration should be infinite or a positive integer (ms), not {self.var.duration}')

        self.delay_stop = self.var.delay_stop
        if not isinstance(self.delay_stop, int) or self.delay_stop < 0:
            raise OSException(f'Stop delay should be 0 or a positive integer (ms), not {self.delay_stop}')

        if self.dummy_mode == 'no':
            self._show_message('\n')
            self._show_message(f"Creating wave file: {self.filename} ...")
            self._check_wave_file()
            self._show_message('Successfully created wave file...')

            self._show_message(f"Period size: {self.period_size} frames")
            self._show_message(f"Period size: {self.data_size} bytes")
            self._show_message(f"Period time: {self.period_time} ms")
            if self.module == PYALSAAUDIO:
                self._show_message(f"Buffer consists: {self.periods} periods")
            self._show_message('')
        else:
            self._show_message('Dummy mode enabled, prepare phase')
        self._prepared = True
        self._prepare_round = self._current_prepare_round()

    def _create_wave_file(self):
        """Opens the wave file; this empties an existing file."""
        try:
            wav_file = wave.open(self.filename, 'wb')
        except Exception as e:
            raise OSException(f"Could not create wave file\n\nMessage: {e}")
        wav_file.setsampwidth(self.samplewidth)
        wav_file.setframerate(self.samplerate)
        wav_file.setnchannels(self.channels)
        return wav_file

    def _check_wave_file(self):
        """Checks in the prepare phase that the file can be written. A new
        file is made, so that its name is taken; an existing one keeps its
        recording until this item runs, which may not happen (run if).
        """
        if not os.path.exists(self.filename):
            self._create_wave_file().close()
            return
        try:
            with open(self.filename, 'ab'):
                pass
        except OSError as e:
            raise OSException(f"Could not create wave file\n\nMessage: {e}")

    def _raise_used_twice(self):
        raise OSException(
            f'`{self.name}` is used twice (a linked copy), so it would record '
            f'both times into one file: use a second {self.item_type} item (a '
            f'copy, not a linked copy) with its own name')

    def run(self):
        # Prepared once, run twice (e.g. a linked copy elsewhere)
        if not self._prepared:
            self._raise_used_twice()
        self._prepared = False
        if self.background:
            self._check_stop_wait()
            # The control items check the keys of the background item
            # that ran last, not of the one that was prepared last
            self._set('pause_resume_key', self.pause_resume)
            # Only a stop can end it: the wait checks this
            self._set('infinite', int(not self.duration_check and not self._allowed_responses_stop))

        if self.dummy_mode == 'no':
            self._wait_until_unlocked()
            wav_file = self._create_wave_file()
            self._reset_key_log()
            self._start_keys()
            self._show_message('Initializing audio recording')
            args = (self.device, wav_file, self.period_size, self.delay_stop)
            if self.background:
                self._start_thread('_record', args)
            else:
                self._record(*args)
        else:
            self._clear_log_variables()
            self.set_item_onset()
            self._set_xruns('dummy mode')
            self._show_message('Dummy mode enabled, NOT recording audio')

    def _record(self, stream, wav_file, chunk, delay_stop):
        # With Cache to RAM: the data that isn't in the file yet
        frames = []
        try:
            self._record_data(stream, wav_file, chunk, delay_stop, frames)
        except BaseException:
            # An abort (Escape) or an error: keep what has been recorded
            try:
                self._write_cache(wav_file, frames)
                wav_file.close()
            except Exception as e:
                # E.g. a full disk: this should not hide the first error
                oslogger.warning(f'could not save the recording: {e}')
            raise

    def _write_cache(self, wav_file, frames):
        if frames:
            self._show_message('Writing data to wav file')
            wav_file.writeframes(b''.join(frames))
            frames.clear()

    def _record_data(self, stream, wav_file, chunk, delay_stop, frames):
        self.overruns = 0
        self.duration_exceeded = False

        self._show_message('Starting audio recording')
        self._empty_input_buffer(stream)
        # Right before the first read, which starts the ALSA stream
        self.start_time = self.set_item_onset()
        # Not after the first read, which waits for a whole period
        self._set_started()

        if TIMESTAMP == 1:
            timestamp_list = []
            timestamp_list.append(str(self.clock.time()))
        elif TIMESTAMP == 2:
            self._show_message(self.clock.time())

        while True:
            # First: a check of the keys takes about 1 ms
            self._process_data(stream, wav_file, chunk, frames)

            if TIMESTAMP == 1:
                timestamp_list.append(str(self.clock.time()))
            elif TIMESTAMP == 2:
                self._show_message(self.clock.time())

            if self._keylist:
                self._check_keys()
            if self._paused():
                self._wait_while_paused(stream)
                self._empty_input_buffer(stream)
            if self.duration_check and not self.duration_exceeded:
                self._check_duration()
            if self._flag('continue') == 0 or self.duration_exceeded:
                if delay_stop >= 1:
                    stop_time = self.clock.time()
                    self._show_message(f"Initializing stopping audio recording with delay for {delay_stop} ms")
                    while self.clock.time() - stop_time <= delay_stop:
                        self._process_data(stream, wav_file, chunk, frames)
                    self._show_message('Delay done')
                    self._show_message('Stopped audio recording')
                break

        if self.module == PYALSAAUDIO:
            stream.drop()
            self._show_message('ALSA stream stopped')

        self._set_item_end()

        self._show_message('Processing audio data done!')
        time_elapsed_processing = int(round(self.clock.time() - self.start_time))
        self._show_message(f"Elapsed time: {time_elapsed_processing} ms")

        self._write_cache(wav_file, frames)
        wav_file_nframes = wav_file.getnframes()
        self.wav_duration = round(float(wav_file_nframes) / float(wav_file.getframerate()) * 1000, 1)

        wav_file.close()
        if self.overruns:
            oslogger.warning(f'{self.overruns} buffer overrun(s) during audio recording: '
                             'parts of the recording are missing')
        counted = self.module == PYALSAAUDIO or (
            self._get('read_packets', False) and isinstance(self._get('packet_buffer_size', 'unknown'), int))
        self._set_xruns(self.overruns if counted else 'unknown')
        self._show_message('Finished audio recording')
        self._show_message(f"Duration recorded wave file: {self.wav_duration} ms")

    def _free_filename(self, path_to_file):
        """Returns path_to_file, or, when that file exists, the first free
        name with _1, _2, ... before the extension.
        """
        if not os.path.exists(path_to_file):
            return path_to_file
        (filename, ext) = os.path.splitext(path_to_file)
        number = 1
        while os.path.exists(f"{filename}_{number}{ext}"):
            number += 1
        return f"{filename}_{number}{ext}"

    def _build_output_file(self):
        extension = '.wav'
        # Make output location relative to location of experiment
        if str(self.var.filename).strip() == '':
            raise OSException('Audio filename is empty')
        rel_loc = os.path.normpath(str(self.var.filename))
        if self.var.logfile is None:
            raise OSException("Path to log file not found.")
        output_file = f"{os.path.normpath(os.path.join(os.path.dirname(self.var.logfile), rel_loc))}{extension}"
        # Check for a subfolder (when it is specified) that it exists and if not, create it
        if os.path.exists(os.path.dirname(output_file)):
            if self.file_exists_action == 'yes':
                output_file = self._free_filename(output_file)
        else:
            if os.path.dirname(rel_loc) != "":
                try:
                    os.makedirs(os.path.dirname(output_file))
                except Exception as e:
                    raise OSException(f"Error creating sound file: {e}")
        return output_file

    def _empty_input_buffer(self, stream):
        """Throws away what the stream has captured before the recording
        starts or goes on. A SoundDevice stream runs from the init item on, so
        its buffer still holds sound from before the onset (up to the whole
        buffer). A sound card opened with PyAlsaAudio starts at the first
        read, but ALSA's PulseAudio device at the init item.
        """
        if self.module == PYALSAAUDIO:
            # The next read prepares and starts it again
            stream.drop()
            return
        # WASAPI reports one packet at a time; new frames keep coming in, so
        # stop when less than 1 ms is left
        while True:
            frames = stream.read_available
            if frames:
                stream.read(frames)
            if frames < self.samplerate / 1000:
                break

    def _process_data(self, stream, wav_file, chunk, frames):
        # Read data from device
        if self.module == PYALSAAUDIO:
            l, data = stream.read()
            # A negative length is an overrun: audio data was lost
            if l < 0:
                self.overruns += 1
        elif self.module == SOUNDDEVICE:
            data = self._read_packet(stream) if self._get('read_packets', False) else bytes(stream.read(chunk)[0])

        # save data to file/ram
        if self.ram_cache == 'yes':
            frames.append(data)
        else:
            wav_file.writeframes(data)

    def _read_packet(self, stream):
        """Waits for the next packet of a WASAPI exclusive stream and returns
        all of it. After a read that ends inside a packet, PortAudio (19.7.0)
        keeps the rest in a buffer that can be too small for it, and drops
        what doesn't fit without an error: with reads of 1024 frames and
        packets of 672, 128 frames were lost every 13312 frames.

        A full buffer is counted as an overrun: this read came too late, and
        the sound card had no room for what came in after that.
        """
        end = time.perf_counter() + PACKET_TIMEOUT
        while True:
            frames = stream.read_available
            if frames:
                buffer_size = self._get('packet_buffer_size', 'unknown')
                if isinstance(buffer_size, int) and frames >= buffer_size:
                    self.overruns += 1
                return bytes(stream.read(frames)[0])
            if time.perf_counter() > end:
                raise OSException(f'The sound device gave no audio for {PACKET_TIMEOUT} s')
            time.sleep(PACKET_POLL_TIME)


class QtAudioDirectRecord(AudioDirectRecord, QtModeIcon):

    icon_var = 'run_in_background'
    icon_suffixes = {'yes': 'background'}

    def __init__(self, name, experiment, script=None):
        AudioDirectRecord.__init__(self, name, experiment, script)
        QtModeIcon.__init__(self, __file__)
