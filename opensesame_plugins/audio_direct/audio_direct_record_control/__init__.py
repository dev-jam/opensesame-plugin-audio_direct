# Copyright (C) 2017-2026 Bob Rosbag <mail@bobrosbag.nl> and contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Audio Direct - waits for, stops, pauses or resumes the background recording"""

from .. import __version__

# The category determines the group for the plugin in the item toolbar
category = "Audio Direct Recording"
# Defines the GUI controls
controls = [
    {
        "type": "combobox",
        "var": "action",
        "label": "Action",
        "name": "combobox_action",
        "options": ["wait", "stop", "pause", "resume"]
    }, {
        "type": "text",
        "label": "<b>wait:</b> until the background recording has ended.<br><b>stop:</b> ends it now.<br><b>pause</b> and <b>resume:</b> the next item starts immediately. A wait or stop is still needed after them."
    }, {
        "type": "text",
        "label": "<small><b>Note:</b> Audio Direct Record Init item at the beginning of the experiment is needed for initialization of the audio device</small>"
    }, {
        "type": "text",
        "label": f"<small>Audio Direct version {__version__}</small>"
    }
]
