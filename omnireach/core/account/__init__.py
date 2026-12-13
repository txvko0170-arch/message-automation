"""Personal-account channel: drives the Rubika web app in a real browser.

The user logs in by hand in a visible browser window (phone number, then
the code Rubika sends).  The app never asks for or stores the login code
or the password.  After login the app reuses the browser profile to send
messages at a slow, human-like pace.
"""

from .browser import AccountBrowser, AccountError, chromium_status, install_chromium
from .client import AccountTransport
from .selectors import DEFAULT_SELECTORS, WebSelectors

__all__ = [
    "AccountBrowser",
    "AccountError",
    "AccountTransport",
    "DEFAULT_SELECTORS",
    "WebSelectors",
    "chromium_status",
    "install_chromium",
]
