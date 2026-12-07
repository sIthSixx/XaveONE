# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""Safe removal of a USB drive on Windows, without PowerShell.

Steps, the same ones the "Safely Remove Hardware" icon follows:

1. Flush the volume so nothing is left in the write cache.
2. Find the disk that holds the volume (by its device number).
3. Ask Plug and Play to eject the removable USB device that owns that disk
   (``CM_Request_Device_EjectW``). Windows checks that no program has a
   file open and tells us who is blocking it if one does.
4. Wait until the drive letter is really gone.

If Plug and Play refuses for an unknown reason, the classic method is tried:
lock the volume, dismount it and eject the media.
"""

from __future__ import annotations

import ctypes
import time
from ctypes import wintypes
from pathlib import Path

from .drives import EjectResult

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_setup = ctypes.WinDLL("setupapi", use_last_error=True)
_cfg = ctypes.WinDLL("cfgmgr32")

GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
FILE_SHARE_READ = 0x1
FILE_SHARE_WRITE = 0x2
OPEN_EXISTING = 3
INVALID_HANDLE = ctypes.c_void_p(-1).value

IOCTL_STORAGE_GET_DEVICE_NUMBER = 0x2D1080
IOCTL_STORAGE_MEDIA_REMOVAL = 0x2D4804
IOCTL_STORAGE_EJECT_MEDIA = 0x2D4808
FSCTL_LOCK_VOLUME = 0x90018
FSCTL_DISMOUNT_VOLUME = 0x90020

DIGCF_PRESENT = 0x2
DIGCF_DEVICEINTERFACE = 0x10
CR_SUCCESS = 0
PNP_VETO_OUTSTANDING_OPEN = 6
PNP_VETO_DEVICE = 5
PNP_VETO_DRIVER = 4
DN_REMOVABLE = 0x4000


class GUID(ctypes.Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD),
                ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8)]


def _guid(text: str) -> GUID:
    import uuid
    value = uuid.UUID(text)
    data4 = (ctypes.c_ubyte * 8)(*value.bytes[8:])
    return GUID(value.time_low, value.time_mid, value.time_hi_version, data4)


GUID_DEVINTERFACE_DISK = _guid("53f56307-b6bf-11d0-94f2-00a0c91efb8b")


class STORAGE_DEVICE_NUMBER(ctypes.Structure):  # noqa: N801 (Windows name)
    _fields_ = [("DeviceType", wintypes.DWORD), ("DeviceNumber", wintypes.DWORD),
                ("PartitionNumber", wintypes.DWORD)]


class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):  # noqa: N801
    _fields_ = [("cbSize", wintypes.DWORD), ("InterfaceClassGuid", GUID),
                ("Flags", wintypes.DWORD), ("Reserved", ctypes.c_size_t)]


class SP_DEVINFO_DATA(ctypes.Structure):  # noqa: N801
    _fields_ = [("cbSize", wintypes.DWORD), ("ClassGuid", GUID),
                ("DevInst", wintypes.DWORD), ("Reserved", ctypes.c_size_t)]


_k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                             wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
_k32.CreateFileW.restype = wintypes.HANDLE
_k32.CloseHandle.argtypes = [wintypes.HANDLE]
_k32.FlushFileBuffers.argtypes = [wintypes.HANDLE]
_k32.DeviceIoControl.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                 ctypes.c_void_p, wintypes.DWORD,
                                 ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
_setup.SetupDiGetClassDevsW.argtypes = [ctypes.POINTER(GUID), wintypes.LPCWSTR, wintypes.HWND,
                                        wintypes.DWORD]
_setup.SetupDiGetClassDevsW.restype = wintypes.HANDLE
_setup.SetupDiEnumDeviceInterfaces.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.POINTER(GUID),
                                               wintypes.DWORD,
                                               ctypes.POINTER(SP_DEVICE_INTERFACE_DATA)]
_setup.SetupDiGetDeviceInterfaceDetailW.argtypes = [wintypes.HANDLE,
                                                    ctypes.POINTER(SP_DEVICE_INTERFACE_DATA),
                                                    ctypes.c_void_p, wintypes.DWORD,
                                                    ctypes.POINTER(wintypes.DWORD),
                                                    ctypes.POINTER(SP_DEVINFO_DATA)]
_setup.SetupDiDestroyDeviceInfoList.argtypes = [wintypes.HANDLE]
_cfg.CM_Get_Parent.argtypes = [ctypes.POINTER(wintypes.DWORD), wintypes.DWORD, wintypes.ULONG]
_cfg.CM_Get_Device_IDW.argtypes = [wintypes.DWORD, wintypes.LPWSTR, wintypes.ULONG, wintypes.ULONG]
_cfg.CM_Get_DevNode_Status.argtypes = [ctypes.POINTER(wintypes.ULONG), ctypes.POINTER(wintypes.ULONG),
                                        wintypes.DWORD, wintypes.ULONG]
_cfg.CM_Request_Device_EjectW.argtypes = [wintypes.DWORD, ctypes.POINTER(ctypes.c_int),
                                          wintypes.LPWSTR, wintypes.ULONG, wintypes.ULONG]


def _volume_path(letter: str) -> str:
    """``D:`` -> the device path of the volume (backslash, backslash, dot, backslash, D:)."""
    return "\\\\.\\" + letter


def _open(path: str, access: int) -> int | None:
    handle = _k32.CreateFileW(path, access, FILE_SHARE_READ | FILE_SHARE_WRITE, None,
                              OPEN_EXISTING, 0, None)
    return None if handle in (None, INVALID_HANDLE) else handle


def _ioctl(handle: int, code: int, in_buf=None, out_buf=None) -> bool:
    returned = wintypes.DWORD()
    return bool(_k32.DeviceIoControl(
        handle, code,
        ctypes.byref(in_buf) if in_buf is not None else None,
        ctypes.sizeof(in_buf) if in_buf is not None else 0,
        ctypes.byref(out_buf) if out_buf is not None else None,
        ctypes.sizeof(out_buf) if out_buf is not None else 0,
        ctypes.byref(returned), None))


def _device_number(path: str) -> int | None:
    handle = _open(path, 0)
    if handle is None:
        return None
    try:
        number = STORAGE_DEVICE_NUMBER()
        return number.DeviceNumber if _ioctl(handle, IOCTL_STORAGE_GET_DEVICE_NUMBER, out_buf=number) else None
    finally:
        _k32.CloseHandle(handle)


def _flush(volume: str) -> None:
    handle = _open(volume, GENERIC_READ | GENERIC_WRITE)
    if handle is not None:
        _k32.FlushFileBuffers(handle)
        _k32.CloseHandle(handle)


def _disk_devinst(number: int) -> int | None:
    """Device instance of the disk with this device number."""
    info = _setup.SetupDiGetClassDevsW(ctypes.byref(GUID_DEVINTERFACE_DISK), None, None,
                                       DIGCF_PRESENT | DIGCF_DEVICEINTERFACE)
    if info in (None, INVALID_HANDLE):
        return None
    try:
        index = 0
        while True:
            iface = SP_DEVICE_INTERFACE_DATA()
            iface.cbSize = ctypes.sizeof(iface)
            if not _setup.SetupDiEnumDeviceInterfaces(info, None, ctypes.byref(GUID_DEVINTERFACE_DISK),
                                                      index, ctypes.byref(iface)):
                return None
            index += 1
            needed = wintypes.DWORD()
            _setup.SetupDiGetDeviceInterfaceDetailW(info, ctypes.byref(iface), None, 0,
                                                    ctypes.byref(needed), None)
            if not needed.value:
                continue
            buffer = ctypes.create_string_buffer(needed.value)
            # cbSize of SP_DEVICE_INTERFACE_DETAIL_DATA_W: 8 on 64-bit, 6 on 32-bit.
            ctypes.c_uint32.from_buffer(buffer).value = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
            devinfo = SP_DEVINFO_DATA()
            devinfo.cbSize = ctypes.sizeof(devinfo)
            if not _setup.SetupDiGetDeviceInterfaceDetailW(info, ctypes.byref(iface), buffer, needed,
                                                           None, ctypes.byref(devinfo)):
                continue
            path = ctypes.wstring_at(ctypes.addressof(buffer) + 4)
            if _device_number(path) == number:
                return devinfo.DevInst
    finally:
        _setup.SetupDiDestroyDeviceInfoList(info)


def _parent(devinst: int) -> int | None:
    parent = wintypes.DWORD()
    return parent.value if _cfg.CM_Get_Parent(ctypes.byref(parent), devinst, 0) == CR_SUCCESS else None


def _removable(devinst: int) -> bool:
    status, problem = wintypes.ULONG(), wintypes.ULONG()
    if _cfg.CM_Get_DevNode_Status(ctypes.byref(status), ctypes.byref(problem), devinst, 0) != CR_SUCCESS:
        return False
    return bool(status.value & DN_REMOVABLE)


def _eject_targets(disk: int) -> list[int]:
    """Device nodes to ask, best first.

    The one Windows ejects is the first removable node above the disk. The
    BitFunx is a composite USB device (disk + other interfaces): the node to
    eject is the whole USB device, two levels above the disk, not the
    interface in between.
    """
    chain = [disk]
    node: int | None = disk
    for _ in range(6):
        node = _parent(node)
        if node is None:
            break
        chain.append(node)
        if _removable(node):
            return [node, disk]
    return chain[:2]


def _request_eject(devinst: int) -> tuple[bool, int, str]:
    veto = ctypes.c_int(0)
    name = ctypes.create_unicode_buffer(260)
    result = _cfg.CM_Request_Device_EjectW(devinst, ctypes.byref(veto), name, 260, 0)
    return result == CR_SUCCESS and veto.value == 0, veto.value, name.value


def _classic_eject(volume: str) -> bool:
    handle = _open(volume, GENERIC_READ | GENERIC_WRITE)
    if handle is None:
        return False
    try:
        for _ in range(10):
            if _ioctl(handle, FSCTL_LOCK_VOLUME):
                break
            time.sleep(0.3)
        else:
            return False
        _ioctl(handle, FSCTL_DISMOUNT_VOLUME)
        allow = ctypes.c_ubyte(0)  # PREVENT_MEDIA_REMOVAL { FALSE }
        _ioctl(handle, IOCTL_STORAGE_MEDIA_REMOVAL, in_buf=allow)
        return _ioctl(handle, IOCTL_STORAGE_EJECT_MEDIA)
    finally:
        _k32.CloseHandle(handle)


def _gone(root: str, seconds: float) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if not Path(root + "\\").exists():
            return True
        time.sleep(0.25)
    return not Path(root + "\\").exists()


def disk_id(letter: str) -> str:
    """Plug and Play id of the disk behind a drive letter ("" if unknown).

    For example ``USBSTOR/DISK&VEN_PICOMC&PROD_MASS_STORAGE&REV_1.0/...``
    (with backslashes) for a BitFunx / PicoMemcard+.
    """
    number = _device_number(_volume_path(letter))
    devinst = _disk_devinst(number) if number is not None else None
    if devinst is None:
        return ""
    buffer = ctypes.create_unicode_buffer(400)
    if _cfg.CM_Get_Device_IDW(devinst, buffer, 400, 0) != CR_SUCCESS:
        return ""
    return buffer.value


def eject(letter: str) -> EjectResult:
    """``letter`` is like ``"D:"``."""
    volume = _volume_path(letter)
    _flush(volume)
    number = _device_number(volume)
    devinst = _disk_devinst(number) if number is not None else None
    veto_type, veto_name = 0, ""
    if devinst is not None:
        targets = _eject_targets(devinst)
        for _attempt in range(3):
            for target in targets:
                ok, veto_type, veto_name = _request_eject(target)
                if ok:
                    return EjectResult(_gone(letter, 6.0))
            if veto_type == PNP_VETO_OUTSTANDING_OPEN:
                break  # a program has files open: retrying will not help
            time.sleep(0.6)
    if veto_type != PNP_VETO_OUTSTANDING_OPEN and _classic_eject(volume) and _gone(letter, 4.0):
        return EjectResult(True)
    reason = "open_files" if veto_type == PNP_VETO_OUTSTANDING_OPEN else ("busy" if veto_type else "")
    return EjectResult(False, reason, veto_name)
