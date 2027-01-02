#!/usr/bin/env python3
"""Maintainer-only GTK3 CSS parser test: python3 scripts/test-gtk3-styles.py -v.

Uses the GTK3 shared library if available (reports a skip if not). This is
headless syntax/property validation, not native Wofi rendering or launch.
"""
import ctypes as C
from ctypes.util import find_library
import os
from pathlib import Path
import re
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
STYLES = ("config/wofi/style.css", "aesthetic/wofi-config/style.css")


class GError(C.Structure):
    _fields_ = [("domain", C.c_uint), ("code", C.c_int), ("message", C.c_char_p)]


class GTK3Styles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        library = find_library("gtk-3")
        if library is None:
            # The system library index may be missing even if the loader can
            # still find GTK3. Skip only a genuinely absent GTK3 soname.
            try:
                cls.gtk = C.CDLL("libgtk-3.so.0")
            except OSError as exc:
                if str(exc).startswith("libgtk-3.so.0: cannot open shared object file: No such file"):
                    raise unittest.SkipTest("GTK3 shared library not found; CSS parser test not run") from exc
                raise
        else:
            # A discovered library that fails to load is an error, not a skip.
            cls.gtk = C.CDLL(library)
        cls.gobject = C.CDLL("libgobject-2.0.so.0")
        cls.glib = C.CDLL("libglib-2.0.so.0")
        if cls.gtk.gtk_get_major_version() != 3:
            raise RuntimeError("Expected the GTK3 shared library")
        print(f"GTK {cls.gtk.gtk_get_major_version()}."
              f"{cls.gtk.gtk_get_minor_version()}.{cls.gtk.gtk_get_micro_version()}")
        cls.gtk.gtk_css_provider_new.argtypes = []
        cls.gtk.gtk_css_provider_new.restype = C.c_void_p
        cls.gtk.gtk_css_provider_load_from_data.argtypes = [
            C.c_void_p, C.c_char_p, C.c_ssize_t, C.POINTER(C.POINTER(GError))
        ]
        cls.gtk.gtk_css_provider_load_from_data.restype = C.c_int
        cls.gobject.g_object_unref.argtypes = [C.c_void_p]
        cls.gobject.g_object_unref.restype = None
        cls.glib.g_error_free.argtypes = [C.POINTER(GError)]
        cls.glib.g_error_free.restype = None

    def parse(self, data):
        # These bundled styles are self-contained. Do not resolve external files
        # or URLs in a syntax-only test, even if a future edit introduces one.
        self.assertIsNone(re.search(rb"@import\b|\burl\s*\(", data, re.IGNORECASE),
                          "External CSS resources are outside this headless test")
        provider = self.gtk.gtk_css_provider_new()
        self.assertTrue(provider)
        error = C.POINTER(GError)()
        try:
            ok = self.gtk.gtk_css_provider_load_from_data(provider, data, len(data), C.byref(error))
            message = error.contents.message.decode("utf-8", errors="replace") if error else None
            return bool(ok), message
        finally:
            if error:
                self.glib.g_error_free(error)
            self.gobject.g_object_unref(provider)

    def test_reviewed_wofi_styles(self):
        for relative in STYLES:
            with self.subTest(style=relative):
                path = ROOT / relative
                self.assertTrue(path.is_file() and not path.is_symlink())
                self.assertFalse(any(parent.is_symlink() for parent in path.parents
                                     if parent.is_relative_to(ROOT)))
                self.assertEqual(self.parse(path.read_bytes()), (True, None))

    def test_rejects_unsupported_generic_transform(self):
        ok, message = self.parse(b"@keyframes fixture { from { transform: scale(0.95); } "
                                 b"to { opacity: 1; } }")
        self.assertFalse(ok)
        self.assertIsNotNone(message)
        self.assertIn("transform", message)


def main():
    # No GTK initialization is called. Remove display/session discovery and use
    # disposable config directories before loading any GTK libraries.
    for key in ("DISPLAY", "WAYLAND_DISPLAY", "WAYLAND_SOCKET", "GDK_BACKEND",
                "DBUS_SESSION_BUS_ADDRESS", "DBUS_STARTER_ADDRESS", "GTK_MODULES", "GTK_PATH"):
        os.environ.pop(key, None)
    with tempfile.TemporaryDirectory(prefix="mermina-css-fixture-") as temporary:
        for key in ("HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME", "XDG_RUNTIME_DIR"):
            os.environ[key] = temporary
        result = unittest.main(exit=False).result
    raise SystemExit(0 if result.wasSuccessful() else 1)


if __name__ == "__main__":
    main()
