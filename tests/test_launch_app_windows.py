"""launch_app on Windows: installed Store/PWA apps by name or AppID, and safe arg splitting."""

from unittest.mock import patch

from openowl.tools import windows as w

APPS = [
    {"Name": "Chrome Remote Desktop", "AppID": "Brave._crx_cmkncekebbplodngbpllndjkfo"},
    {"Name": "Chrome Remote Desktop", "AppID": "remotedesktop.google.com-906A0B3D_h2dphjv1brgng!App"},
    {"Name": "Outlook", "AppID": "Microsoft.OutlookForWindows_8wekyb3d8bbwe!Microsoft.OutlookforWindows"},
]


def test_installed_package_beats_browser_shortcut():
    with patch.object(w, "_start_apps", return_value=APPS):
        assert w._find_start_app("chrome remote desktop") == APPS[1]["AppID"]


def test_unknown_app_name_returns_none():
    with patch.object(w, "_start_apps", return_value=APPS):
        assert w._find_start_app("Nope") is None


def test_explicit_app_id_forms():
    assert w._windows_app_id("shell:AppsFolder\\a.b_x!App") == "a.b_x!App"
    assert w._windows_app_id("a.b_x!App") == "a.b_x!App"
    assert w._windows_app_id("C:\\Program Files\\x.exe") is None


def test_windows_arg_split_keeps_backslashes():
    assert w._split_args('C:\\x\\y "a b"', windows=True) == ["C:\\x\\y", "a b"]


def test_launch_falls_back_to_start_app_by_name():
    outlook = APPS[2]["AppID"]
    with patch.object(w, "get_platform", return_value="windows"), \
         patch.object(w.subprocess, "Popen", side_effect=FileNotFoundError("no exe")), \
         patch.object(w, "_find_start_app", return_value=outlook), \
         patch.object(w, "_launch_windows_app_id",
                      return_value={"success": True, "pid": None, "app_id": outlook}) as launch:
        result = w.do_launch_app("Outlook")
    assert result["success"] is True
    launch.assert_called_once_with(outlook)
