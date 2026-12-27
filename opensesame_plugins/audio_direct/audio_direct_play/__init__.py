# Copyright (C) 2017-2026 Bob Rosbag <mail@bobrosbag.nl> and contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Audio Direct - plays audio in the foreground or background"""

from .. import __version__

# The category determines the group for the plugin in the item toolbar
category = "Audio Direct Playback"
# Defines the GUI controls
controls = [
    {
        "type": "filepool",
        "var": "filename",
        "label": "Audio Filename",
        "name": "filepool_filename"
    }, {
        "type": "line_edit",
        "var": "duration",
        "label": "Duration (ms or sound)",
        "name": "line_edit_duration"
    }, {
        "type": "line_edit",
        "var": "delay",
        "label": "Delay (ms)",
        "name": "line_edit_delay"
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
        "label": "Preload",
        "name": "checkbox_ram_cache"
    }, {
        "type": "checkbox",
        "var": "run_in_background",
        "label": "Run in the background",
        "name": "checkbox_run_in_background"
    }, {
        "type": "text",
        "label": "<b>Foreground:</b> the item waits until the playback has ended before the next item starts.<br><b>Background:</b> the next item starts immediately. An Audio Direct Play Control item waits for the playback, or stops, pauses or resumes it."
    }, {
        "type": "text",
        "label": "<small><b>Note:</b> Audio Direct Play Init item at the beginning of the experiment is needed for initialization of the audio device</small>"
    }, {
        "type": "text",
        "label": f"<small>Audio Direct version {__version__}</small>"
    }
]
