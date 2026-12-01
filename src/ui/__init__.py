"""Public UI classes, loaded when first requested."""
from importlib import import_module

_MODULES = {
    "MainWindow": "main_window",
    "EmailSenderPage": "email_sender_page",
    "DashboardPage": "dashboard_page",
    "SearchPage": "search_page",
    "ResultsPage": "results_page",
    "EditPage": "edit_page",
    "MonitorPage": "monitor_page",
    "SettingsPage": "settings_page",
    "LogViewerPage": "log_viewer_page",
}

__all__ = list(_MODULES)


def __getattr__(name):
    if name not in _MODULES:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    cls = getattr(import_module(f".{_MODULES[name]}", __name__), name)
    globals()[name] = cls
    return cls

# 1.5.3
