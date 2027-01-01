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

from libqtopensesame.items.qtautoplugin import QtAutoPlugin

from .audio_direct_item import ALSA, PYALSAAUDIO, SOUNDDEVICE, WASAPI


class QtAudioDirectInitItem(QtAutoPlugin):
    """GUI of the init items: the host API list follows the chosen module
    (SoundDevice; PyAlsaAudio shows ALSA, disabled), the device list
    follows the module and the host API, the module, host API and device
    are disabled in dummy mode, and WASAPI exclusive mode is only enabled
    for SoundDevice with host API WASAPI.

    A module, host API or device that isn't available on this computer (or
    that comes from a variable) is added to its list, so that the item keeps
    it until the user chooses another one.
    """

    def init_edit_widget(self):
        super().init_edit_widget()
        # The host API chosen per module and the device chosen per module and
        # host API, when switching between them
        self.host_api_selected = {}
        self.host_api_device_selected = {}
        # The last message about settings that are not available
        self.unavailable = []

    def _setting(self, name):
        """Returns a setting as it is in the script (not evaluated: a
        variable has no value in the GUI).
        """
        return str(self.var.get(name, default='', _eval=False))

    def _host_api_list(self, module):
        if module == PYALSAAUDIO:
            return [ALSA]
        return self._get('host_api_dict').get(module, [])

    def _device_host_api(self, module, device_name):
        """Returns the host API of the first device with that name, else of
        the first device of the module, or '' without devices.
        """
        if module == PYALSAAUDIO:
            return ALSA
        device_list = self._get('device_dict').get(module, [])
        if not device_list:
            return ''
        position = device_list.index(device_name) if device_name in device_list else 0
        return self._get('device_host_api_dict')[module][position]

    def _device_list(self, module, host_api):
        device_list = self._get('device_dict').get(module, [])
        if module == PYALSAAUDIO:
            return device_list
        host_apis = self._get('device_host_api_dict').get(module, [])
        return [name for name, device_host_api in zip(device_list, host_apis) if device_host_api == host_api]

    def _fill(self, combobox, name, values):
        """Shows the values in a combobox with the setting selected, which is
        added when it isn't one of them. Without a setting: the first value.
        Returns the setting.
        """
        setting = self._setting(name)
        if setting == '' and values:
            setting = values[0]
            self.var.set(name, setting)
        if setting not in values:
            values = values + [setting]
        combobox.clear()
        combobox.addItems(values)
        combobox.setCurrentIndex(values.index(setting))
        return setting

    def _fill_modules(self):
        self.current_module = self._fill(self.combobox_module, 'module', self._get('module_list'))

    def _fill_host_apis(self):
        if self._setting('host_api') == '':
            self.var.host_api = self._device_host_api(self.current_module, self._setting('device_name'))
        self.current_host_api = self._fill(
            self.combobox_host_api, 'host_api', self._host_api_list(self.current_module))

    def _fill_devices(self):
        self._fill(self.combobox_device_name, 'device_name',
                   self._device_list(self.current_module, self.current_host_api))

    def _notify_unavailable(self):
        """Tells once which settings are not available on this computer, when
        the user sees the item. OpenSesame also loads items that are not
        opened yet (preload_items), and drops their notifications.
        """
        if self.tabwidget.current_item() != self.name:
            return
        unavailable = []
        for name, label, values in (
                ('module', 'module', self._get('module_list')),
                ('host_api', 'host API', self._host_api_list(self.current_module)),
                ('device_name', 'device', self._device_list(self.current_module, self.current_host_api))):
            setting = self._setting(name)
            # Not for a variable
            if setting not in values and setting != '' and '{' not in setting and '[' not in setting:
                unavailable.append(f'{label} "{setting}"')
        if unavailable and unavailable != self.unavailable and self._setting('dummy_mode') != 'yes':
            # Timeout 0: until the user closes it
            self.extension_manager.fire(
                'notify', category='info', timeout=0,
                message=f'Not available on this computer: {", ".join(unavailable)}. "{self.name}" keeps '
                        f'this setting until you choose another one.')
        self.unavailable = unavailable

    def apply_edit_changes(self):
        if not QtAutoPlugin.apply_edit_changes(self) or self.lock:
            return False
        self.custom_interactions()
        return True

    def edit_widget(self):
        if self.lock:
            return
        self.lock = True
        # Before the controls are set to the settings: also after a change in
        # the script
        self._fill_modules()
        self._fill_host_apis()
        self._fill_devices()
        w = QtAutoPlugin.edit_widget(self)
        self._set_enabled()
        self._notify_unavailable()
        self.lock = False
        return w

    def custom_interactions(self):
        """Lets the lists follow a choice of the user."""
        module, host_api = self._setting('module'), self._setting('host_api')
        device_name = self._setting('device_name')
        if self.current_module != module:
            device_selected_dict = self._get('device_selected_dict')
            device_selected_dict[self.current_module] = device_name
            self.host_api_selected[self.current_module] = self.current_host_api
            self.current_module = module
            self.var.device_name = device_selected_dict.get(module, '')
            self.var.host_api = self.host_api_selected.get(module, '')
            self._fill_host_apis()
            self._fill_devices()
        elif self.current_host_api != host_api:
            self.host_api_device_selected[module, self.current_host_api] = device_name
            self.current_host_api = host_api
            self.var.device_name = self.host_api_device_selected.get((module, host_api), '')
            self._fill_devices()
        self._set_enabled()

    def _set_enabled(self):
        # Not evaluated: it may come from a variable. Then they stay enabled.
        enabled = self._setting('dummy_mode') != 'yes'
        self.combobox_module.setEnabled(enabled)
        self.combobox_host_api.setEnabled(enabled and self.current_module != PYALSAAUDIO)
        self.combobox_device_name.setEnabled(enabled)
        # With a variable OpenSesame disables the checkbox, else the next edit
        # would replace the variable
        self.checkbox_wasapi_exclusive.setEnabled(
            self.current_module == SOUNDDEVICE and self.current_host_api == WASAPI
            and self._setting('wasapi_exclusive') in ('yes', 'no'))
