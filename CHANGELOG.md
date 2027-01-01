# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](http://keepachangelog.com/en/1.0.0/)
and this project adheres to [Semantic Versioning](http://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.1.1] - 2027-01-02

- fixed: the message that the module, host API or device of an init item isn't available on this computer (1.1.0) was usually not shown: OpenSesame loads the items in the background after opening an experiment, and drops their messages. It now comes when you open the item
- changed: that message stays until you close it, instead of 5 s

## [1.1.0] - 2027-01-01

- fixed: a play or record item, or a control item with *wait*, waited forever for an earlier background item that could not end any more: a recording without a duration or stop key, or a playback or recording that was paused without a duration or keys. That is now an error that says which item still runs
- fixed: stop and pause/resume keys did nothing with Caps Lock or Shift, or when the setting had another case than the key (e.g. Q): keys are now case-insensitive and have the same synonyms as in a keyboard_response
- fixed: a background item with a stop or pause/resume key took key presses away from a keyboard_response that ran at the same time (Linux, backends legacy and xpyriment), and the keyboard_response took the stop key: responses were missing, or the key did nothing. Background items now read only their own keys and leave all of them for the other items, as they did under Windows
- fixed: Escape during a background item with keys was sometimes taken by its thread: after Q the experiment went on, until the control item. Only the experiment itself reads Escape now
- fixed: with SoundDevice the init items listed the input and the output devices together, so the first choice of a new play init item could be a microphone (and a device name that exists for both could be the wrong one). They now list only the devices that can play or record
- fixed: a play item that is used twice in one sequence (a linked copy) was stopped at once the second time when the first was ended with the stop key, and with *Preload* off the second one failed on a closed file
- fixed: with *Do not overwrite existing files* off, a record item emptied the existing recording in its prepare phase, also when the item was then skipped (run if) or the experiment stopped before it. It now does that right before the recording
- added: a warning when two init items of the same kind are prepared together (e.g. both in one sequence): the last one replaced the device and the settings of the first without a message
- fixed: an init item that was prepared again (e.g. in a loop) closed the device while a background item still used it. It now stops that item first, with a warning
- fixed: a "plughw:" device gave an error when the sound card didn't support the sample rate or the number of channels, while ALSA converts these (as the README says). The period size is then compared by its duration
- fixed: after an error about settings that the device doesn't support, the audio device stayed open
- fixed: the init items could not be loaded, also not in dummy mode, when PortAudio could not start on the computer. SoundDevice is then not available
- fixed: a recording with *Cache to RAM* was lost when the experiment was aborted (Escape) or an error stopped it during the recording. What was recorded until then is now saved, as without the cache
- fixed: a pause gave an error with an ALSA device that can't pause. The queued periods (up to one buffer) are then played first, as with SoundDevice, and the sound or the recording goes on after the pause
- fixed: with a duration longer than the sound, the stop key of a foreground play item did nothing after the end of the sound: it now ends the wait
- fixed: under Windows, a background item missed a stop or pause/resume key that was pressed and released between two checks (once per period)
- fixed: opening an init item on another computer replaced its module, host API and device by those of that computer. The item now keeps them: what isn't available there is added to the list, with a message, until you choose another one
- fixed: an init item could not be opened when *Dummy Mode* or another setting came from a variable (e.g. {dummy}), and *WASAPI exclusive mode* lost its variable at the next edit
- fixed: a recording in WASAPI exclusive mode waited forever, also for its duration and a stop, when the sound device gave no audio. After 5 s it now ends with an error
- fixed: with WASAPI and 1 channel, on a device that only accepts 2 channels, a sound played twice as fast with gaps, and a recording was half as fast with half of it missing (read in the code of PortAudio 19.7.0, which doesn't convert 1 channel to 2 for the way the items play and record). Now the init item gives an error: use 2 channels
- added: a warning when a device doesn't support the bit depth in WASAPI exclusive mode and PortAudio converts to a lower one. The README said that such a device can't be opened
- added: the variable audio_direct_[kind]_bitdepth_actual: the bit depth that the sound card uses (Linux) or that PortAudio opened the device with (WASAPI exclusive mode), which is another one than the chosen one when ALSA or PortAudio converts. "unknown" when the system doesn't report it

## [1.0.0] - 2026-12-27

- added: first version, a new plugin that replaces opensesame-plugin-audio_low_latency for new experiments, made from its version 14.2.4. Its history until then is in the changelog of that plugin. The differences:
- changed: 6 items instead of 14. audio_direct_play and audio_direct_record have the setting *Run in the background* (before: the _fg and _bg_start items); audio_direct_play_control and audio_direct_record_control have the setting *Action* with wait, stop, pause or resume (before: four items). Both settings can come from a variable, and the icon shows the mode
- changed: time_[item_name] of the play and record items is the onset of the sound or the recording (before: the start of the item, with the onset in time_stimulus_onset_[item_name]); time_stimulus_offset_[item_name] is now time_end_[item_name], and NA in dummy mode
- changed: the variables for the keys, wav_duration and wait_to_finish have the name of the item in them, so two items in one trial don't overwrite each other's values
- changed: the variables of the log file and the shared state on the experiment begin with audio_direct_ instead of audio_low_latency_
- removed: the delay before the start; see the README for what to use instead. The stop delay of a recording is still there
- fixed: a recording with SoundDevice began with sound from before its onset, and had sound from a pause, up to the whole buffer: that buffer is now emptied first
- fixed: with a stop or pause key, a recording started about 1 ms after its onset timestamp, because the keys were checked first. Now it always reads one period before it checks them
- fixed: with SoundDevice a playback ended when its last period was written, up to one buffer before the end of the sound: a wait in the background, and a foreground item with a set duration, went on too early, and time_end_[item_name] was too early. They now wait until the sound has been played, as with PyAlsaAudio. wait_to_finish is now only the time from there to the set duration, and 0 without one
- fixed: with PyAlsaAudio and a device of a sound server (seen with PulseAudio), the first recording began with the sound from the init item on, up to 24 s, and was that much longer than its duration. Devices of a sound card ("hw:", "plughw:") didn't have this
- fixed: a recording in WASAPI exclusive mode missed short parts, without an error: with 4 periods of 1024 frames (48 kHz, Realtek) 2.7 ms every 0.28 s. It now reads whole packets of the sound card instead of whole periods, so its duration is rounded to those. With a much larger buffer (24 periods) about 1% is still missing: see the README
- added: overruns are counted for a recording in WASAPI exclusive mode, whose small buffer can overflow (before: "unknown", so a missing part went unnoticed)

[Unreleased]: https://github.com/dev-jam/opensesame-plugin-audio_direct/compare/1.1.1...HEAD
[1.1.1]: https://github.com/dev-jam/opensesame-plugin-audio_direct/compare/1.1.0...1.1.1
[1.1.0]: https://github.com/dev-jam/opensesame-plugin-audio_direct/compare/1.0.0...1.1.0
[1.0.0]: https://github.com/dev-jam/opensesame-plugin-audio_direct/releases/tag/1.0.0
