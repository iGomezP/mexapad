"""Windows Bluetooth adapter: power off a controller by dropping its link.

The DS4 has no "turn off" command. When the host closes the Bluetooth
connection, the controller shuts down, the same way a PS4 turns it off.
"""

import ctypes
import sys
from ctypes import wintypes

IOCTL_BTH_DISCONNECT_DEVICE = 0x41000C


def bth_addr(mac: str) -> int:
    """BTH_ADDR: the MAC as a 64-bit number (stored little-endian)."""
    return int(mac.replace(":", ""), 16)


class _FindRadioParams(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD)]


def disconnect(mac: str) -> None:
    """Drop the Bluetooth link of the device with this MAC on every radio."""
    if sys.platform != "win32":
        raise OSError("Powering off is only supported on Windows")
    bthprops = ctypes.WinDLL("bthprops.cpl", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    bthprops.BluetoothFindFirstRadio.restype = wintypes.HANDLE
    bthprops.BluetoothFindFirstRadio.argtypes = [
        ctypes.POINTER(_FindRadioParams), ctypes.POINTER(wintypes.HANDLE),
    ]
    bthprops.BluetoothFindNextRadio.restype = wintypes.BOOL
    bthprops.BluetoothFindNextRadio.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.HANDLE)]
    bthprops.BluetoothFindRadioClose.argtypes = [wintypes.HANDLE]
    kernel32.DeviceIoControl.restype = wintypes.BOOL
    kernel32.DeviceIoControl.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
        ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p,
    ]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

    params = _FindRadioParams(ctypes.sizeof(_FindRadioParams))
    radio = wintypes.HANDLE()
    find = bthprops.BluetoothFindFirstRadio(ctypes.byref(params), ctypes.byref(radio))
    if not find:
        raise OSError("No Bluetooth radio found")
    address = ctypes.c_ulonglong(bth_addr(mac))
    error = 0
    try:
        while True:
            returned = wintypes.DWORD()
            ok = kernel32.DeviceIoControl(
                radio, IOCTL_BTH_DISCONNECT_DEVICE, ctypes.byref(address),
                ctypes.sizeof(address), None, 0, ctypes.byref(returned), None,
            )
            if not ok:
                error = ctypes.get_last_error()
            kernel32.CloseHandle(radio)
            if ok:
                return
            if not bthprops.BluetoothFindNextRadio(find, ctypes.byref(radio)):
                break
    finally:
        bthprops.BluetoothFindRadioClose(find)
    raise OSError(ctypes.FormatError(error).strip() if error else "Disconnect failed")
