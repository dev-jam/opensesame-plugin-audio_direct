# Copyright (C) 2017-2026 Bob Rosbag <mail@bobrosbag.nl> and contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Audio Direct - records audio in the foreground or background"""

from .. import __version__

# The category determines the group for the plugin in the item toolbar
category = "Audio Direct Recording"
# Defines the GUI controls
controls = [
    {
        "type": "line_edit",
        "var": "filename",
        "label": "Audio Filename (without .wav)",
        "name": "line_edit_filename"
    }, {
        "type": "checkbox",
        "var": "file_exists_action",
        "label": "Do not overwrite existing files, automatically append suffix",
        "name": "checkbox_file_exists_action"
    }, {
        "type": "line_edit",
        "var": "duration",
        "label": "Duration (ms or infinite)",
        "name": "line_edit_duration"
    }, {
        "type": "line_edit",
        "var": "delay_start",
        "label": "Start delay (ms)",
        "name": "line_edit_delay_start"
    }, {
        "type": "line_edit",
        "var": "delay_stop",
        "label": "Stop delay (ms)",
        "name": "line_edit_delay_stop"
    }, {
        "type": "line_edit",
        "var": "pause_resume",
        "label": "Pause/Resume keys (separated by ;)",
        "name": "line_edit_pause_resume"
    }, {
        "type": "line_edit",
        "var": "stop",
        "label": "Stop keys (separated by ;)",
        "name": "line_edit_stop"
    }, {
        "type": "checkbox",
        "var": "ram_cache",
        "label": "Cache to RAM",
        "name": "checkbox_ram_cache"
    }, {
        "type": "checkbox",
        "var": "run_in_background",
        "label": "Run in the background",
        "name": "checkbox_run_in_background"
    }, {
        "type": "text",
        "label": "<b>Foreground:</b> the item waits until the recording has ended before the next item starts.<br><b>Background:</b> the next item starts immediately. An Audio Direct Record Control item waits for the recording, or stops, pauses or resumes it."
    }, {
        "type": "text",
        "label": "<small><b>Note:</b> Audio Direct Record Init item at the beginning of the experiment is needed for initialization of the audio device</small>"
    }, {
        "type": "text",
        "label": f"<small>Audio Direct version {__version__}</small>"
    }
]
