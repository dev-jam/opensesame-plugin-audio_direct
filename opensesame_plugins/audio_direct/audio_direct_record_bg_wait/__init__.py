# Copyright (C) 2017-2026 Bob Rosbag <mail@bobrosbag.nl> and contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Audio Direct - waits until the background audio recording has finished"""

from .. import __version__

# The category determines the group for the plugin in the item toolbar
category = "Audio Direct Recording"
# The item type of this item in experiments made before 14.0.0
aliases = ["audio_direct_record_wait"]
# Defines the GUI controls
controls = [
    {
        "type": "text",
        "label": "<small><b>Note:</b> Audio Direct Record Init item at the beginning of the experiment is needed for initialization of the audio device</small>"
    }, {
        "type": "text",
        "label": f"<small>Audio Direct version {__version__}</small>"
    }
]
