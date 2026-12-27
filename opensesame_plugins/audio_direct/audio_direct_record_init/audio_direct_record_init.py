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

from ..audio_direct_init_item import AudioDirectInitItem
from ..qt_audio_direct_init_item import QtAudioDirectInitItem


class AudioDirectRecordInit(AudioDirectInitItem):

    kind = 'record'


class QtAudioDirectRecordInit(AudioDirectRecordInit, QtAudioDirectInitItem):

    def __init__(self, name, experiment, script=None):
        AudioDirectRecordInit.__init__(self, name, experiment, script)
        QtAudioDirectInitItem.__init__(self, __file__)
