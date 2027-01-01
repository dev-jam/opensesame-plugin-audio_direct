OpenSesame Plugin: Audio Direct
==========

*An OpenSesame plugin for playing and recording audio files with low, predictable latency.*  

Copyright (C) 2017-2026 Bob Rosbag and contributors


## About

The main goal of this plugin is to play and record audio with minimal and predictable latencies, for a high accuracy and precision. The init items offer two modules:

- **PyAlsaAudio** uses the Linux ALSA audio system directly; it gave the best results within Python (Linux only).
- **SoundDevice (PortAudio)** is cross-platform: Linux and Windows (macOS not tested).

This plugin replaces [opensesame-plugin-audio_low_latency](https://github.com/dev-jam/opensesame-plugin-audio_low_latency) for new experiments: it does the same with fewer items, and [time_[item_name]](#timestamps) is the onset of the sound. Its items have other names, so both can be installed, and existing experiments go on working with the old plugin. Use one of them in an experiment: an "hw:" device can be opened only once.

The plugin has three items for playback and three for recording:

- **audio_direct_play_init** and **audio_direct_record_init** open the audio device. Put them at the start of the experiment.
- **audio_direct_play** plays a wave file, until the end of the sound or the set duration.
- **audio_direct_record** records a wave file, for the set duration or until a stop.
- **audio_direct_play_control** and **audio_direct_record_control** control a playback or recording in the background.

**Foreground and background.** The play and record items have the setting *Run in the background*:

- Off (foreground): the item waits until the playback or recording has ended before the next item starts.
- On (background): the next item starts immediately, while the sound plays or is recorded. Each playback or recording in the background needs a control item after it, with one of these actions:
    - *wait* waits until it has ended.
    - *stop* ends it now.
    - *pause* and *resume* do that and go on to the next item. They come before the wait or stop.

The icon of an item in the overview shows its mode. Both settings can also come from a variable, e.g. of a loop: `{background}` with the values yes and no, `{action}` with wait, stop, pause and resume.

**A picture and a sound with a time between them.** There is no delay setting: the time between two items comes from the first one.

- A sound 150 ms after a picture: a sketchpad with duration 150, then audio_direct_play. For a sound at the same time as the picture, give the sketchpad duration 0.
- With responses from the picture on: a sketchpad with duration 0, a keyboard_response with timeout 150, audio_direct_play in the background, a second keyboard_response that runs only if the first had no response (`[response_first] = None`, with the name of the first one), then audio_direct_play_control. The reaction time from the picture is `time_[keyboard_response] + response_time_[keyboard_response] - time_[sketchpad]`. After a response within the 150 ms the sound starts at once. A button box with a collection in the background (opensesame-plugin-bitsi, opensesame-plugin-radboudbox) doesn't have that, and needs only one collection: start it right after the sketchpad with duration 0, then an advanced_delay of 150 and audio_direct_play.

The *Stop delay* of the record item keeps recording this many ms after the stop (a stop key or the duration), e.g. for the end of a spoken response.


## Timestamps

- **time_[item_name]** of a play or record item is the onset of the sound or the recording: the time right before the first period is written to the audio device, or read from it. It is not the start of the item, just as the time of a sketchpad is the moment that it appears. In the background it is known before the next item starts.
- **time_end_[item_name]** is the end of the playback or recording. In the background it is NA until then, so log it after the control item. For a playback this is when the last period has been played. PyAlsaAudio waits for that itself; SoundDevice can't, so there it is calculated from the onset and the length of the sound. After a stop, SoundDevice doesn't wait: the item ends at once, and the sound up to one buffer later.
- The latency of the sound card comes on top of the onset and isn't in the timestamp: Python can't measure it. PortAudio's own estimate is logged separately (audio_direct_[kind]_portaudio_latency). Measure it with your own equipment.
- With SoundDevice the audio device captures from the init item on. The record item empties that buffer right before the onset, and after a pause, so the recording doesn't start with older sound. What the driver itself still holds, up to about one period, can't be removed.
- The keys (stop, pause/resume) are checked once per period, so their timestamps are up to one period late.

**Keys in the background.** A background item reads only its own keys (stop, pause/resume), and leaves every key press for the other items: a keyboard_response that runs at the same time gets all responses, also the stop key when that is one of its allowed responses. So the participant's response can stop the sound too. Exception: with the backend psycho on Linux such a shared key goes to one of the two.

**Timing in the background.** A background playback or recording runs in a thread of the experiment, which needs Python's lock (the GIL) to write or read each period and to take its timestamps; while the main thread of the experiment holds it, the next period comes late (a buffer underrun or overrun when that is later than the buffer allows) and the timestamps are late. So while one runs (until its control item with wait or stop, or the end of the experiment), the plugin sets Python's switch interval to 0.1 ms (`sys.setswitchinterval()`, 5 ms by default), and with the legacy backend it replaces `clock.sleep()` by one with the same timing that doesn't hold the GIL in its busy wait (pygame's does: the whole duration below 24 ms). With garbage collection disabled (OpenSesame's default) every sequence collects garbage at its end, which holds the GIL for about 20 ms; while a background item runs, that collection only collects the youngest objects (about 1 ms), and the next sequence after the last background item collects fully again. The control item restores all this, unless another background item that uses the same protection still runs (a background playback and recording at the same time, or opensesame-plugin-radboudbox 7.1.3 or later): the last one that ends restores it. The init items warn when the experiment has a background item of radboudbox 7.1.0, 7.1.1 or 7.1.2, which don't share (all of) it. Measured on a test computer without a sound card (PyAlsaAudio on a paced fake device, periods of 256 frames x 2 at 44.1 kHz, sketchpads of 20 ms during the sound), there were no underruns, and time_end_[item_name] was late by a median of 0.6 ms, at most about 3 ms. Code that holds the GIL for long, e.g. an inline script calling `pygame.time.delay()` itself, still delays the thread.

**Stopping a playback** (a stop key, or a control item with *stop*): the periods that are still queued (up to one buffer) are played, so the sound ends without a click, up to one buffer after the stop (e.g. 93 ms with 4 periods of 1024 frames at 44.1 kHz); a smaller buffer ends it sooner. With PyAlsaAudio the keys are also checked while the last periods of a sound play.


**Pausing a playback**: PyAlsaAudio stops the sound at once and goes on at the same place. With SoundDevice, and with an ALSA device that can't pause (a message in the debug window says so in verbose mode), the periods that are still queued (up to one buffer) are played first.


## Measured timing

Measured with the sound detection of a BITSI 2018 buttonbox and, for the recordings, a cable from the line out to the line in: onboard sound card (Realtek), 16 bit, 4 periods of 1024 frames, backend legacy, 44.1 kHz on Linux and 48 kHz on Windows 11. Median and range in ms, of 60 sounds and 10 recordings. Another sound card gives other values.

| System | Module and device | `time_[item_name]` to the sound | Playing and recording together |
|---|---|---|---|
| Linux | PyAlsaAudio, "hw:" | 1 (0 to 2) | 0.6 (-0.1 to 1.7) |
| Linux | SoundDevice, "(hw:X,Y)" | 1 (0 to 2) | 1.0 (-0.4 to 1.7) |
| Windows | SoundDevice, WASAPI exclusive mode | 2 (1 to 2) | 3.1 (2.3 to 4.0) |
| Windows | SoundDevice, MME | 10 (10 to 12) | 20 (19 to 21) |
| Windows | SoundDevice, WASAPI shared mode | 17 (13 to 22) | 24 (14 to 25) |

The last column is how much later the sound starts in the recording than the timestamps of both items say. In the background the times were the same as in the foreground. In WASAPI exclusive mode the first 0.8 ms of each sound was not heard.


## Devices and files

Linux (PyAlsaAudio): "hw:" devices use the sound card directly, so the card must support the bit depth, sample rate and number of channels; "plughw:" devices let ALSA convert what the card doesn't support. With verbose mode on, the debug window shows when ALSA converts the sample rate or the channels.

A record item can't be used twice as a linked copy (e.g. twice in one sequence): each use needs its own recording, so use a second record item (a copy, not a linked copy) with its own name. A record item in a loop is fine.

Recordings are saved as [Audio Filename].wav in the folder of the log file; a filename with a folder (e.g. recordings/subject_1) saves into that folder below the log folder and creates it when needed, and a full path is used as it is.

Linux (SoundDevice): devices of PortAudio's OSS host API (/dev/dsp, the OSS emulation of the kernel) are not listed: they bypass ALSA, so the sound card and the actual sizes can't be found; use PyAlsaAudio, or the ALSA devices of SoundDevice. An experiment with such a device gives an error.


## Variables in the log file

[kind] is play or record:

- Init items: audio_direct_[kind]_module, _device_name, _period_size, _period_time, _period_time_exact, _periods, _buffer_size (the period size times the number of periods), _buffer_time (with SoundDevice, PortAudio is asked for a buffer of that size and rounds it: see _buffer_size_actual), _bitdepth, _samplewidth, _samplerate and _channels; and audio_direct_[kind]_soundcard, _period_size_actual, _buffer_size_actual and _bitdepth_actual (see below); with SoundDevice also audio_direct_[kind]_portaudio_latency: the latency in ms that PortAudio reports for the stream, and audio_direct_[kind]_host_api: the host API of the device, e.g. "Windows WASAPI" (on all systems, "dummy mode" in dummy mode); with SoundDevice also audio_direct_[kind]_wasapi_exclusive (yes when WASAPI exclusive mode is used, else no).
- The play and record items: time_[item_name] and time_end_[item_name], see [Timestamps](#timestamps). In dummy mode time_end is NA.
- Buffer underruns and overruns: audio_direct_play_underruns_[item_name] and audio_direct_record_overruns_[item_name]: the number of underruns (periods of the sound that were not played) or overruns (parts of the recording that are missing) during that item, set when the playback or recording ends (in the background NA until then). With PyAlsaAudio a number, also for a recording with SoundDevice in WASAPI exclusive mode (the number of times that its buffer was full); else with SoundDevice "unknown": PortAudio doesn't report them for WASAPI, and with ALSA it reports them one write late, also those of the pause between two sounds, so they can't be counted per item. "dummy mode" in dummy mode. A warning in the debug window still reports them too.
- Keys: audio_direct_[kind]_key_presses_[item_name] and audio_direct_[kind]_key_timestamps_[item_name], separated by ';'.
- The play items: audio_direct_play_wav_duration_[item_name], the duration of the wave file, and audio_direct_play_wait_to_finish_[item_name], the time from the end of the sound until the set duration (0 without one; in the foreground the item waits for it), both in ms (wait_to_finish is NA in dummy mode).

The host API, WASAPI and PortAudio variables exist only with SoundDevice: a text that shows them (e.g. in a feedback item) stops with an error when the experiment uses PyAlsaAudio. To show a default instead, write e.g. {var.get('audio_direct_play_host_api', 'n/a')}.

The sound card (audio_direct_[kind]_soundcard) is found as follows:

- Linux (PyAlsaAudio, and the "(hw:X,Y)" devices of SoundDevice): the codec of an onboard (HD Audio) device, e.g. "Realtek ALC1220", else the name of the card, e.g. "MOTU M2", from /proc/asound. Devices that are not on a sound card, such as "default" with a sound server, "pipewire" or "null", give "unknown".
- Windows and macOS (SoundDevice): the device name, e.g. "Speakers (Realtek(R) Audio)".
- In dummy mode: "dummy mode".

The period size and buffer size that are actually used, in frames (audio_direct_[kind]_period_size_actual and _buffer_size_actual):

- Linux (PyAlsaAudio devices on a sound card, also through a plug or dmix device such as "default:CARD=X", and the "(hw:X,Y)" devices of SoundDevice): the hardware parameters of the sound card, from /proc/asound. With PyAlsaAudio, a period size or number of periods other than the chosen one is an error; when ALSA converts the sample rate ("plughw:"), the period is as long as the chosen one, so its number of frames here is another (e.g. 1115 instead of 1024 for 44.1 to 48 kHz); with SoundDevice, a period size other than the chosen one is a warning in the debug window, and the buffer size is not checked (PortAudio is asked for a buffer of the chosen number of periods and may round it). Other devices, such as "default" with a sound server, "pipewire" or "null", give "unknown".
- Windows, SoundDevice with a WASAPI device: the buffer size of WASAPI (from PortAudio); the period size is "unknown". Other host APIs (MME, ASIO) give "unknown" for both: PortAudio doesn't report them.
- macOS: "unknown".
- In dummy mode: "dummy mode".

The bit depth that is actually used (audio_direct_[kind]_bitdepth_actual). It is another one than audio_direct_[kind]_bitdepth when ALSA or PortAudio converts; a lower one means that the sound or the recording lost precision:

- Linux, for the same devices as above: the format that the sound card is set to, from /proc/asound. A card with 24 bit samples in a 32 bit format gives 32.
- Windows, SoundDevice in WASAPI exclusive mode: the bit depth that PortAudio opened the device with. In shared mode, and with MME and ASIO, it is "unknown": there the Windows mixer or the driver sets the format of the sound card.
- Other devices and macOS: "unknown"; in dummy mode "dummy mode".


## Windows

With SoundDevice, through PortAudio:

- Host API: Windows lists most devices once per host API (MME, Windows WASAPI, ...), often with the same name. The init item lists the devices of the chosen host API, so it is always clear which one a device uses. PyAlsaAudio uses ALSA directly: its host API is "ALSA" and can't be changed. MME and WASAPI in shared mode play and record through the Windows mixer: Windows may convert the bit depth and the sample rate, and the latency is higher (MME the highest). WASAPI in shared mode only accepts the sample rate set in the Windows sound settings. With WASAPI, 1 channel only works when the device itself has 1 channel (PortAudio can't convert it the way the items play and record); otherwise the init item gives an error: choose 2 channels, with sound files of 2 channels, or MME. The host API choice also works on Linux and macOS.
- WASAPI exclusive mode (SoundDevice): the device is used by the experiment alone, without the Windows mixer, so the sample rate and the buffer reach the sound card; the device must support the sample rate, or it can't be opened. When the device doesn't support the bit depth, PortAudio converts it to one that the device does support; a lower one (e.g. 16 instead of 24 bit) gives a warning in the debug window, and audio_direct_[kind]_bitdepth_actual has the one that is used. Other programs can't play sound on that device during the experiment. It can only be switched on with host API "Windows WASAPI"; with another host API it is not used. In exclusive mode the sound card plays its buffer again as long as no new data comes in (between sounds the items write nothing), which sounds as ringing after a sound that doesn't end in silence: the play items therefore write one buffer of silence after each sound and when they pause, so they end about one buffer (e.g. 43 ms) later, when the sound has been played. A recording in exclusive mode is read in packets of the sound card (e.g. 14 ms), so its duration is rounded to those instead of to whole periods. Such a recording can miss a part when Windows wakes the experiment too late: the buffer of the sound card is small there, also when you choose more periods (measured, Realtek, 48 kHz: 21 ms with 4 periods of 1024 frames, 43 ms with 8). It happened once in 10 recordings of 1.5 s (8 ms missing). These moments are counted as overruns (see audio_direct_record_overruns_[item_name] above) and give a warning. With 12 or more periods of 1024 frames a part was missing at every read, so use at most 8. For a recording that must be complete, use shared mode or MME, which have a larger buffer; the latency is then longer.
- ASIO: the plugin makes SoundDevice load its PortAudio library with ASIO (it sets the environment variable SD_ENABLE_ASIO before SoundDevice is imported), so ASIO devices are listed. This doesn't work when SoundDevice was imported before the plugin (e.g. by an inline script) or uses another PortAudio library (e.g. from conda). PortAudio loads every installed ASIO driver when SoundDevice is imported, also when an ASIO device isn't used. The ASIO buffer size is set in the driver's control panel; PortAudio doesn't report the buffer it uses, so the actual sizes are "unknown".
- DirectSound and WDM-KS devices are not listed: the items play and record with blocking reads and writes, which PortAudio does not support for them (with DirectSound nothing was played or recorded, without an error; WDM-KS devices could not be opened). An experiment with such a device gives an error.


## Installation

Install the plugin with pip, in the Python environment of OpenSesame:

    pip install opensesame-plugin-audio_direct


## License

This plugin is free software: you can redistribute it and/or modify it under the terms of the GNU General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version (GPL-3.0-or-later).

The full license text is in the file `COPYING`, and is also available at <https://www.gnu.org/licenses/gpl-3.0.html>.

This plugin contains works of others. Icons are derivatives of the Faience icon theme, Faenza icon theme and Papirus icon theme.


## Documentation

Installation instructions and documentation on OpenSesame are available on the documentation website:

- <https://osdoc.cogsci.nl/>
