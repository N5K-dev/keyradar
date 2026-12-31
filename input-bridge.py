#!/usr/bin/env python3
"""
KB+M Pro Overlay — Zero-Dependency Windows Raw Input & WebSocket/HTTP Bridge
=============================================================================
Captures global Keyboard, Mouse Clicks, Scroll Wheel, and TRUE Hardware Raw
Mouse Movement (even when FPS games lock the cursor!) via Win32 Raw Input
(RIDEV_INPUTSINK) — using ONLY Python's standard library (zero pip installs).

Serves index.html over HTTP AND streams live JSON input events over WebSocket
on the same port (default: http://127.0.0.1:16899 / ws://127.0.0.1:16899).

Usage:
    python input-bridge.py [--host 127.0.0.1] [--port 16899] [--rate 125]
"""

import argparse
import base64
import ctypes
from ctypes import wintypes
import hashlib
import json
import mimetypes
import os
import signal
import socket
import struct
import sys
import threading
import time

if sys.platform != "win32":
    print("[ERROR] input-bridge.py requires Windows (Win32 Raw Input API).")
    sys.exit(1)

# =============================================================================
# 1. WIN32 RAW INPUT STRUCTURES & API DECLARATIONS (64-bit & 32-bit safe)
# =============================================================================
user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
WPARAM = ctypes.c_size_t
LPARAM = ctypes.c_ssize_t
HCURSOR = wintypes.HANDLE
HICON = wintypes.HANDLE
HBRUSH = wintypes.HANDLE

WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, WPARAM, LPARAM)

WM_DESTROY = 0x0002
WM_INPUT = 0x00FF
HWND_MESSAGE = wintypes.HWND(-3)

RID_INPUT = 0x10000003
RIDEV_INPUTSINK = 0x00000100
RIM_TYPEMOUSE = 0
RIM_TYPEKEYBOARD = 1

RI_KEY_BREAK = 0x0001
RI_KEY_E0 = 0x0002
RI_KEY_E1 = 0x0004

MOUSE_MOVE_ABSOLUTE = 0x0001

RI_MOUSE_LEFT_BUTTON_DOWN = 0x0001
RI_MOUSE_LEFT_BUTTON_UP = 0x0002
RI_MOUSE_RIGHT_BUTTON_DOWN = 0x0004
RI_MOUSE_RIGHT_BUTTON_UP = 0x0008
RI_MOUSE_MIDDLE_BUTTON_DOWN = 0x0010
RI_MOUSE_MIDDLE_BUTTON_UP = 0x0020
RI_MOUSE_BUTTON_4_DOWN = 0x0040
RI_MOUSE_BUTTON_4_UP = 0x0080
RI_MOUSE_BUTTON_5_DOWN = 0x0100
RI_MOUSE_BUTTON_5_UP = 0x0200
RI_MOUSE_WHEEL = 0x0400
RI_MOUSE_HWHEEL = 0x0800


class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT),
        ("style", wintypes.UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wintypes.HINSTANCE),
        ("hIcon", HICON),
        ("hCursor", HCURSOR),
        ("hbrBackground", HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
        ("hIconSm", HICON),
    ]


class RAWINPUTDEVICE(ctypes.Structure):
    _fields_ = [
        ("usUsagePage", wintypes.USHORT),
        ("usUsage", wintypes.USHORT),
        ("dwFlags", wintypes.DWORD),
        ("hwndTarget", wintypes.HWND),
    ]


class RAWINPUTHEADER(ctypes.Structure):
    _fields_ = [
        ("dwType", wintypes.DWORD),
        ("dwSize", wintypes.DWORD),
        ("hDevice", wintypes.HANDLE),
        ("wParam", WPARAM),
    ]


class _RAWMOUSE_BUTTONS(ctypes.Structure):
    _fields_ = [
        ("usButtonFlags", wintypes.USHORT),
        ("usButtonData", wintypes.USHORT),
    ]


class _RAWMOUSE_UNION(ctypes.Union):
    _fields_ = [
        ("ulButtons", wintypes.ULONG),
        ("buttons", _RAWMOUSE_BUTTONS),
    ]


class RAWMOUSE(ctypes.Structure):
    _fields_ = [
        ("usFlags", wintypes.USHORT),
        ("u", _RAWMOUSE_UNION),
        ("ulRawButtons", wintypes.ULONG),
        ("lLastX", wintypes.LONG),
        ("lLastY", wintypes.LONG),
        ("ulExtraInformation", wintypes.ULONG),
    ]


class RAWKEYBOARD(ctypes.Structure):
    _fields_ = [
        ("MakeCode", wintypes.USHORT),
        ("Flags", wintypes.USHORT),
        ("Reserved", wintypes.USHORT),
        ("VKey", wintypes.USHORT),
        ("Message", wintypes.UINT),
        ("ExtraInformation", wintypes.ULONG),
    ]


class _RAWINPUT_DATA(ctypes.Union):
    _fields_ = [
        ("mouse", RAWMOUSE),
        ("keyboard", RAWKEYBOARD),
    ]


class RAWINPUT(ctypes.Structure):
    _fields_ = [
        ("header", RAWINPUTHEADER),
        ("data", _RAWINPUT_DATA),
    ]


class POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


class MSG(ctypes.Structure):
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("message", wintypes.UINT),
        ("wParam", WPARAM),
        ("lParam", LPARAM),
        ("time", wintypes.DWORD),
        ("pt", POINT),
    ]


# Explicit Win32 signatures to prevent pointer truncation on 64-bit Windows
kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
kernel32.GetModuleHandleW.restype = wintypes.HMODULE

user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, WPARAM, LPARAM]
user32.DefWindowProcW.restype = LRESULT

user32.RegisterClassExW.argtypes = [ctypes.POINTER(WNDCLASSEXW)]
user32.RegisterClassExW.restype = wintypes.ATOM

user32.CreateWindowExW.argtypes = [
    wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
]
user32.CreateWindowExW.restype = wintypes.HWND

user32.DestroyWindow.argtypes = [wintypes.HWND]
user32.DestroyWindow.restype = wintypes.BOOL

user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, WPARAM, LPARAM]
user32.PostMessageW.restype = wintypes.BOOL

user32.PostQuitMessage.argtypes = [ctypes.c_int]
user32.PostQuitMessage.restype = None

user32.RegisterRawInputDevices.argtypes = [
    ctypes.POINTER(RAWINPUTDEVICE), wintypes.UINT, wintypes.UINT
]
user32.RegisterRawInputDevices.restype = wintypes.BOOL

user32.GetRawInputData.argtypes = [
    wintypes.HANDLE, wintypes.UINT, wintypes.LPVOID,
    ctypes.POINTER(wintypes.UINT), wintypes.UINT
]
user32.GetRawInputData.restype = wintypes.UINT

user32.GetMessageW.argtypes = [
    ctypes.POINTER(MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT
]
user32.GetMessageW.restype = wintypes.BOOL

user32.TranslateMessage.argtypes = [ctypes.POINTER(MSG)]
user32.TranslateMessage.restype = wintypes.BOOL

user32.DispatchMessageW.argtypes = [ctypes.POINTER(MSG)]
user32.DispatchMessageW.restype = LRESULT

user32.GetKeyState.argtypes = [ctypes.c_int]
user32.GetKeyState.restype = ctypes.c_short


# =============================================================================
# 2. HARDWARE SCANCODE -> W3C KeyboardEvent.code MAPPING (ANSI + ISO ES)
# =============================================================================
SCANCODE_MAP = {
    0x01: "Escape",
    0x02: "Digit1",
    0x03: "Digit2",
    0x04: "Digit3",
    0x05: "Digit4",
    0x06: "Digit5",
    0x07: "Digit6",
    0x08: "Digit7",
    0x09: "Digit8",
    0x0A: "Digit9",
    0x0B: "Digit0",
    0x0C: "Minus",
    0x0D: "Equal",
    0x0E: "Backspace",
    0x0F: "Tab",
    0x10: "KeyQ",
    0x11: "KeyW",
    0x12: "KeyE",
    0x13: "KeyR",
    0x14: "KeyT",
    0x15: "KeyY",
    0x16: "KeyU",
    0x17: "KeyI",
    0x18: "KeyO",
    0x19: "KeyP",
    0x1A: "BracketLeft",
    0x1B: "BracketRight",
    0x1C: "Enter",
    0x1D: "ControlLeft",
    0x1E: "KeyA",
    0x1F: "KeyS",
    0x20: "KeyD",
    0x21: "KeyF",
    0x22: "KeyG",
    0x23: "KeyH",
    0x24: "KeyJ",
    0x25: "KeyK",
    0x26: "KeyL",
    0x27: "Semicolon",
    0x28: "Quote",
    0x29: "Backquote",
    0x2A: "ShiftLeft",
    0x2B: "Backslash",
    0x2C: "KeyZ",
    0x2D: "KeyX",
    0x2E: "KeyC",
    0x2F: "KeyV",
    0x30: "KeyB",
    0x31: "KeyN",
    0x32: "KeyM",
    0x33: "Comma",
    0x34: "Period",
    0x35: "Slash",
    0x36: "ShiftRight",
    0x37: "NumpadMultiply",
    0x38: "AltLeft",
    0x39: "Space",
    0x3A: "CapsLock",
    0x3B: "F1",
    0x3C: "F2",
    0x3D: "F3",
    0x3E: "F4",
    0x3F: "F5",
    0x40: "F6",
    0x41: "F7",
    0x42: "F8",
    0x43: "F9",
    0x44: "F10",
    0x45: "Pause",
    0x46: "ScrollLock",
    0x47: "Numpad7",
    0x48: "Numpad8",
    0x49: "Numpad9",
    0x4A: "NumpadSubtract",
    0x4B: "Numpad4",
    0x4C: "Numpad5",
    0x4D: "Numpad6",
    0x4E: "NumpadAdd",
    0x4F: "Numpad1",
    0x50: "Numpad2",
    0x51: "Numpad3",
    0x52: "Numpad0",
    0x53: "NumpadDecimal",
    0x54: "PrintScreen",
    0x56: "IntlBackslash",  # ISO < > key next to Left Shift
    0x57: "F11",
    0x58: "F12",
    0x59: "NumpadEqual",
    0x64: "F13",
    0x65: "F14",
    0x66: "F15",
    0x70: "KanaMode",
    0x73: "IntlRo",
    0x7D: "IntlYen",
}

SCANCODE_E0_MAP = {
    0x10: "MediaTrackPrevious",
    0x19: "MediaTrackNext",
    0x1C: "NumpadEnter",
    0x1D: "ControlRight",
    0x20: "AudioVolumeMute",
    0x22: "MediaPlayPause",
    0x24: "MediaStop",
    0x2E: "AudioVolumeDown",
    0x30: "AudioVolumeUp",
    0x35: "NumpadDivide",
    0x37: "PrintScreen",
    0x38: "AltRight",
    0x45: "NumLock",
    0x46: "Pause",
    0x47: "Home",
    0x48: "ArrowUp",
    0x49: "PageUp",
    0x4B: "ArrowLeft",
    0x4D: "ArrowRight",
    0x4F: "End",
    0x50: "ArrowDown",
    0x51: "PageDown",
    0x52: "Insert",
    0x53: "Delete",
    0x5B: "MetaLeft",
    0x5C: "MetaRight",
    0x5D: "ContextMenu",
}

VK_FALLBACK_MAP = {
    0x08: "Backspace",
    0x09: "Tab",
    0x0D: "Enter",
    0x13: "Pause",
    0x14: "CapsLock",
    0x1B: "Escape",
    0x20: "Space",
    0x21: "PageUp",
    0x22: "PageDown",
    0x23: "End",
    0x24: "Home",
    0x25: "ArrowLeft",
    0x26: "ArrowUp",
    0x27: "ArrowRight",
    0x28: "ArrowDown",
    0x2C: "PrintScreen",
    0x2D: "Insert",
    0x2E: "Delete",
    0x5B: "MetaLeft",
    0x5C: "MetaRight",
    0x5D: "ContextMenu",
    0x90: "NumLock",
    0x91: "ScrollLock",
}


def resolve_key_code(make_code: int, flags: int, vkey: int):
    # Ignore synthetic prefix bytes / fake shifts (VKey == 0xFF)
    if vkey == 0xFF or make_code == 0x00:
        return None
    if vkey == 0x13:
        return "Pause"
    if vkey == 0x90:
        return "NumLock"

    is_e0 = bool(flags & RI_KEY_E0)
    is_e1 = bool(flags & RI_KEY_E1)
    if is_e1:
        return "Pause" if make_code == 0x1D else None

    if is_e0:
        code = SCANCODE_E0_MAP.get(make_code)
        if code:
            return code
    code = SCANCODE_MAP.get(make_code)
    if code:
        return code
    return VK_FALLBACK_MAP.get(vkey)


def get_lock_states():
    return {
        "caps": bool(user32.GetKeyState(0x14) & 1),
        "num": bool(user32.GetKeyState(0x90) & 1),
        "scroll": bool(user32.GetKeyState(0x91) & 1),
    }


# =============================================================================
# 3. ZERO-DEPENDENCY SINGLE-PORT HTTP + RFC 6455 WEBSOCKET SERVER
# =============================================================================
WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


def encode_ws_text_frame(payload_bytes: bytes) -> bytes:
    n = len(payload_bytes)
    if n < 126:
        header = struct.pack("!BB", 0x81, n)
    elif n < 65536:
        header = struct.pack("!BBH", 0x81, 126, n)
    else:
        header = struct.pack("!BBQ", 0x81, 127, n)
    return header + payload_bytes


class InputBridgeServer:
    def __init__(self, host: str, port: int, base_dir: str, flush_hz: int = 125):
        self.host = host
        self.port = port
        self.base_dir = os.path.abspath(base_dir)
        self.flush_interval = max(0.004, 1.0 / max(30, min(250, flush_hz)))

        self.clients = set()
        self.clients_lock = threading.Lock()
        self.running = True

        self.pressed_keys = set()
        self.pressed_mouse = set()
        self.pending_dx = 0
        self.pending_dy = 0
        self.move_lock = threading.Lock()
        self.last_abs = None

        self.server_sock = None
        self.hwnd = None

    def broadcast_json(self, obj: dict):
        with self.clients_lock:
            if not self.clients:
                return
            targets = list(self.clients)

        frame = encode_ws_text_frame(json.dumps(obj, separators=(",", ":")).encode("utf-8"))
        dead = []
        for conn in targets:
            try:
                conn.sendall(frame)
            except OSError:
                dead.append(conn)
        if dead:
            with self.clients_lock:
                for conn in dead:
                    self.clients.discard(conn)
                    try:
                        conn.close()
                    except OSError:
                        pass

    def flush_mouse_deltas(self):
        with self.move_lock:
            dx = self.pending_dx
            dy = self.pending_dy
            self.pending_dx = 0
            self.pending_dy = 0
        if dx != 0 or dy != 0:
            self.broadcast_json({"t": "mm", "dx": dx, "dy": dy})

    def _mouse_flush_loop(self):
        while self.running:
            time.sleep(self.flush_interval)
            self.flush_mouse_deltas()

    def handle_raw_keyboard(self, kb: RAWKEYBOARD):
        code = resolve_key_code(kb.MakeCode, kb.Flags, kb.VKey)
        if not code:
            return
        is_up = bool(kb.Flags & RI_KEY_BREAK)
        if is_up:
            if code in self.pressed_keys:
                self.pressed_keys.discard(code)
            self.broadcast_json({"t": "ku", "c": code})
        else:
            # Skip OS auto-repeat events while already held
            if code in self.pressed_keys:
                return
            self.pressed_keys.add(code)
            msg = {"t": "kd", "c": code}
            if code in ("CapsLock", "NumLock", "ScrollLock"):
                msg["locks"] = get_lock_states()
            self.broadcast_json(msg)

    def handle_raw_mouse(self, m: RAWMOUSE):
        # 1. Mouse buttons
        bf = m.u.buttons.usButtonFlags
        if bf:
            btn_events = (
                (RI_MOUSE_LEFT_BUTTON_DOWN, "LMB", True),
                (RI_MOUSE_LEFT_BUTTON_UP, "LMB", False),
                (RI_MOUSE_RIGHT_BUTTON_DOWN, "RMB", True),
                (RI_MOUSE_RIGHT_BUTTON_UP, "RMB", False),
                (RI_MOUSE_MIDDLE_BUTTON_DOWN, "MMB", True),
                (RI_MOUSE_MIDDLE_BUTTON_UP, "MMB", False),
                (RI_MOUSE_BUTTON_4_DOWN, "MB4", True),
                (RI_MOUSE_BUTTON_4_UP, "MB4", False),
                (RI_MOUSE_BUTTON_5_DOWN, "MB5", True),
                (RI_MOUSE_BUTTON_5_UP, "MB5", False),
            )
            for mask, btn_id, is_down in btn_events:
                if bf & mask:
                    if is_down:
                        self.pressed_mouse.add(btn_id)
                        self.broadcast_json({"t": "md", "b": btn_id})
                    else:
                        self.pressed_mouse.discard(btn_id)
                        self.broadcast_json({"t": "mu", "b": btn_id})

            if bf & RI_MOUSE_WHEEL:
                delta = ctypes.c_int16(m.u.buttons.usButtonData).value
                if delta != 0:
                    self.broadcast_json({"t": "mw", "d": 1 if delta > 0 else -1, "v": delta})
            if bf & RI_MOUSE_HWHEEL:
                delta = ctypes.c_int16(m.u.buttons.usButtonData).value
                if delta != 0:
                    self.broadcast_json({"t": "mhw", "d": 1 if delta > 0 else -1, "v": delta})

        # 2. Mouse movement deltas (raw relative sensor counts, or absolute fallback)
        if m.usFlags & MOUSE_MOVE_ABSOLUTE:
            ax, ay = int(m.lLastX), int(m.lLastY)
            if self.last_abs is not None:
                dx = max(-200, min(200, (ax - self.last_abs[0]) // 32))
                dy = max(-200, min(200, (ay - self.last_abs[1]) // 32))
                if dx or dy:
                    with self.move_lock:
                        self.pending_dx += dx
                        self.pending_dy += dy
            self.last_abs = (ax, ay)
        else:
            dx, dy = int(m.lLastX), int(m.lLastY)
            if dx != 0 or dy != 0:
                with self.move_lock:
                    self.pending_dx += dx
                    self.pending_dy += dy

    def _serve_http_file(self, conn: socket.socket, req_path: str):
        path_only = req_path.split("?", 1)[0].split("#", 1)[0]
        if path_only in ("/", "", "/index.html"):
            rel = "index.html"
        elif path_only == "/health":
            body = json.dumps({
                "ok": True,
                "protocol": "kbm-pro-v1",
                "clients": len(self.clients),
            }).encode("utf-8")
            resp = (
                b"HTTP/1.1 200 OK\r\n"
                b"Content-Type: application/json; charset=utf-8\r\n"
                b"Access-Control-Allow-Origin: *\r\n"
                b"Cache-Control: no-store\r\n"
                + f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n".encode("ascii")
                + body
            )
            conn.sendall(resp)
            return
        else:
            rel = path_only.lstrip("/").replace("/", os.sep)

        full_path = os.path.abspath(os.path.join(self.base_dir, rel))
        if not full_path.startswith(self.base_dir) or not os.path.isfile(full_path):
            body = b"404 Not Found"
            conn.sendall(
                b"HTTP/1.1 404 Not Found\r\nContent-Type: text/plain\r\n"
                + f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n".encode("ascii")
                + body
            )
            return

        ctype, _ = mimetypes.guess_type(full_path)
        if not ctype:
            ctype = "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            ctype += "; charset=utf-8"

        with open(full_path, "rb") as f:
            body = f.read()

        headers = (
            "HTTP/1.1 200 OK\r\n"
            f"Content-Type: {ctype}\r\n"
            f"Content-Length: {len(body)}\r\n"
            "Cache-Control: no-store, no-cache, must-revalidate, max-age=0\r\n"
            "Pragma: no-cache\r\n"
            "Expires: 0\r\n"
            "Connection: close\r\n\r\n"
        ).encode("ascii")
        conn.sendall(headers + body)

    def _handle_client(self, conn: socket.socket, addr):
        try:
            conn.settimeout(5.0)
            raw = b""
            while b"\r\n\r\n" not in raw and len(raw) < 16384:
                chunk = conn.recv(4096)
                if not chunk:
                    return
                raw += chunk
            if b"\r\n\r\n" not in raw:
                return

            header_text = raw.split(b"\r\n\r\n", 1)[0].decode("iso-8859-1", errors="replace")
            lines = header_text.split("\r\n")
            if not lines:
                return
            parts = lines[0].split(" ")
            if len(parts) < 2:
                return
            method, req_path = parts[0].upper(), parts[1]

            headers = {}
            for line in lines[1:]:
                if ":" in line:
                    k, v = line.split(":", 1)
                    headers[k.strip().lower()] = v.strip()

            # WebSocket upgrade check
            if headers.get("upgrade", "").lower() == "websocket" and "sec-websocket-key" in headers:
                ws_key = headers["sec-websocket-key"]
                accept = base64.b64encode(
                    hashlib.sha1((ws_key + WS_GUID).encode("ascii")).digest()
                ).decode("ascii")
                resp = (
                    "HTTP/1.1 101 Switching Protocols\r\n"
                    "Upgrade: websocket\r\n"
                    "Connection: Upgrade\r\n"
                    f"Sec-WebSocket-Accept: {accept}\r\n\r\n"
                ).encode("ascii")
                conn.sendall(resp)
                conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                conn.settimeout(None)

                with self.clients_lock:
                    self.clients.add(conn)
                    cnt = len(self.clients)
                print(f"[WS+] Overlay conectado ({addr[0]}:{addr[1]}) — clientes activos: {cnt}", flush=True)

                # Send welcome packet + current lock states
                hello = {
                    "t": "hello",
                    "proto": "kbm-pro-v1",
                    "locks": get_lock_states(),
                    "keys": list(self.pressed_keys),
                    "mouse": list(self.pressed_mouse),
                }
                conn.sendall(encode_ws_text_frame(json.dumps(hello).encode("utf-8")))

                # Keep reading client frames (handle ping / close)
                while self.running:
                    hdr = conn.recv(2)
                    if len(hdr) < 2:
                        break
                    opcode = hdr[0] & 0x0F
                    masked = bool(hdr[1] & 0x80)
                    plen = hdr[1] & 0x7F
                    if plen == 126:
                        ext = conn.recv(2)
                        if len(ext) < 2:
                            break
                        plen = struct.unpack("!H", ext)[0]
                    elif plen == 127:
                        ext = conn.recv(8)
                        if len(ext) < 8:
                            break
                        plen = struct.unpack("!Q", ext)[0]
                    mask_key = conn.recv(4) if masked else b""
                    payload = b""
                    while len(payload) < plen:
                        chunk = conn.recv(plen - len(payload))
                        if not chunk:
                            break
                        payload += chunk
                    if masked and len(mask_key) == 4:
                        payload = bytes(b ^ mask_key[i % 4] for i, b in enumerate(payload))

                    if opcode == 0x8:  # Close
                        break
                    elif opcode == 0x9:  # Ping -> Pong
                        pong = struct.pack("!BB", 0x8A, len(payload)) + payload
                        conn.sendall(pong)
            elif method == "GET":
                self._serve_http_file(conn, req_path)
        except OSError:
            pass
        finally:
            removed = False
            with self.clients_lock:
                if conn in self.clients:
                    self.clients.discard(conn)
                    removed = True
                    cnt = len(self.clients)
            if removed:
                print(f"[WS-] Overlay desconectado — clientes activos: {cnt}", flush=True)
            try:
                conn.close()
            except OSError:
                pass

    def _accept_loop(self):
        self.server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server_sock.bind((self.host, self.port))
        self.server_sock.listen(16)
        self.server_sock.settimeout(0.5)

        while self.running:
            try:
                conn, addr = self.server_sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            t = threading.Thread(target=self._handle_client, args=(conn, addr), daemon=True)
            t.start()

    def stop(self):
        self.running = False
        if self.hwnd:
            try:
                user32.PostMessageW(self.hwnd, WM_DESTROY, 0, 0)
            except Exception:
                pass
        if self.server_sock:
            try:
                self.server_sock.close()
            except OSError:
                pass

    def run(self):
        # Start HTTP/WS server & mouse delta coalescer in background threads
        srv_thread = threading.Thread(target=self._accept_loop, daemon=True)
        srv_thread.start()
        flush_thread = threading.Thread(target=self._mouse_flush_loop, daemon=True)
        flush_thread.start()

        # Hidden Win32 message-only window for Raw Input
        raw_buf = ctypes.create_string_buffer(256)
        hdr_size = ctypes.sizeof(RAWINPUTHEADER)

        def wnd_proc(hwnd, msg, wparam, lparam):
            if msg == WM_INPUT:
                size = wintypes.UINT(ctypes.sizeof(raw_buf))
                res = user32.GetRawInputData(
                    wintypes.HANDLE(lparam),
                    RID_INPUT,
                    raw_buf,
                    ctypes.byref(size),
                    hdr_size,
                )
                if res != 0xFFFFFFFF and res >= hdr_size:
                    ri = ctypes.cast(raw_buf, ctypes.POINTER(RAWINPUT)).contents
                    if ri.header.dwType == RIM_TYPEKEYBOARD:
                        self.handle_raw_keyboard(ri.data.keyboard)
                    elif ri.header.dwType == RIM_TYPEMOUSE:
                        self.handle_raw_mouse(ri.data.mouse)
                return 0
            elif msg == WM_DESTROY:
                user32.PostQuitMessage(0)
                return 0
            return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

        wnd_proc_cb = WNDPROC(wnd_proc)
        hinstance = kernel32.GetModuleHandleW(None)
        cls_name = f"KBMOverlayRawInput_{os.getpid()}"

        wc = WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
        wc.lpfnWndProc = wnd_proc_cb
        wc.hInstance = hinstance
        wc.lpszClassName = cls_name

        if not user32.RegisterClassExW(ctypes.byref(wc)):
            raise OSError(f"RegisterClassExW failed: {ctypes.get_last_error()}")

        self.hwnd = user32.CreateWindowExW(
            0, cls_name, "KBMOverlayBridge", 0,
            0, 0, 0, 0,
            HWND_MESSAGE, None, hinstance, None
        )
        if not self.hwnd:
            raise OSError(f"CreateWindowExW failed: {ctypes.get_last_error()}")

        # Register BOTH Mouse (Usage=2) and Keyboard (Usage=6) with RIDEV_INPUTSINK
        devices = (RAWINPUTDEVICE * 2)(
            RAWINPUTDEVICE(0x01, 0x02, RIDEV_INPUTSINK, self.hwnd),
            RAWINPUTDEVICE(0x01, 0x06, RIDEV_INPUTSINK, self.hwnd),
        )
        if not user32.RegisterRawInputDevices(devices, 2, ctypes.sizeof(RAWINPUTDEVICE)):
            raise OSError(f"RegisterRawInputDevices failed: {ctypes.get_last_error()}")

        print("============================================================", flush=True)
        print("  KB+M PRO OVERLAY — BRIDGE GLOBAL ACTIVO (Raw Input 100%)  ", flush=True)
        print("============================================================", flush=True)
        print(f"  Overlay HTTP : http://{self.host}:{self.port}/", flush=True)
        print(f"  WebSocket    : ws://{self.host}:{self.port}/", flush=True)
        print("  Captura      : Teclado + Ratón + Movimiento Raw (incluso FPS)", flush=True)
        print("  Para detener : Cierra esta ventana o pulsa Ctrl+C", flush=True)
        print("============================================================", flush=True)

        msg = MSG()
        while self.running:
            ret = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if ret <= 0:
                break
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))


def main():
    parser = argparse.ArgumentParser(description="KB+M Pro Overlay Raw Input Bridge")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=16899, help="HTTP + WebSocket port (default: 16899)")
    parser.add_argument("--rate", type=int, default=125, help="Mouse delta flush rate in Hz (default: 125)")
    args = parser.parse_args()

    base_dir = os.path.dirname(os.path.abspath(__file__))
    bridge = InputBridgeServer(args.host, args.port, base_dir, flush_hz=args.rate)

    def handle_sigint(signum, frame):
        print("\n[INFO] Deteniendo bridge...", flush=True)
        bridge.stop()

    signal.signal(signal.SIGINT, handle_sigint)
    signal.signal(signal.SIGTERM, handle_sigint)

    try:
        bridge.run()
    except KeyboardInterrupt:
        bridge.stop()


if __name__ == "__main__":
    main()
