"""Mac app entry point: double-click to open the setup page in your browser.

PyInstaller bundles this file, qbo_sole_close.py, the qbo_rule program and Python into
"QBO Sole Close.app". Your app keys and QuickBooks connection live in your Mac's Keychain;
your chosen accounts and the log live in ~/Library/Application Support/qbo_sole_close/.
"""
import os
import subprocess
import sys
import urllib.parse
import urllib.request
import webbrowser


def alert(message):
    """Show a message in a dialog: a double-clicked app has no Terminal to print to."""
    text = message.replace("\\", "\\\\").replace('"', '\\"')
    subprocess.run(["osascript", "-e",
                    f'display dialog "{text}" with title "QBO Sole Close" buttons {{"OK"}} default button "OK"'],
                   check=False)


def page_address(q, cfg):
    """The address the setup page answers to (the same rule SetupServer uses)."""
    redirect = urllib.parse.urlparse(cfg["redirect_uri"])
    return redirect.netloc if redirect.hostname in q.LOCAL_HOSTS else f"localhost:{q.local_port(cfg)}"


def page_running(address):
    """True when a setup page already answers at `address` (it asks /ping, which never calls QuickBooks)."""
    try:
        with urllib.request.urlopen(f"http://{address}/ping", timeout=3) as resp:
            return b"qbo_sole_close setup" in resp.read()
    except OSError:
        return False


def main():
    if getattr(sys, "frozen", False):
        # The app carries its own certificate list, since a Mac may have no Python installed.
        import certifi
        os.environ["SSL_CERT_FILE"] = certifi.where()
    import qbo_sole_close as q
    q.DATA_DIR.mkdir(parents=True, exist_ok=True)
    if getattr(sys, "frozen", False):
        os.chmod(q.DATA_DIR, 0o700)   # the app's own folder: only you can open it
    cfg, _ = q.setup_config()
    told = q.migrate_secrets()   # keys or a connection an older version left in a file
    if told:
        alert("\n".join(told))
    if not q.has_keys(cfg):   # first launch: ask for the keys in a native dialog
        told = q.enter_keys(cfg)
        cfg, _ = q.setup_config()   # the dialog may have chosen production and its redirect address
        if not q.has_keys(cfg):
            alert(told)
    address = page_address(q, cfg)
    if page_running(address):   # already open from an earlier double-click: show it again
        webbrowser.open(f"http://{address}/")
        return
    sys.argv = [sys.argv[0], "setup"]
    try:
        q.main()
    except SystemExit as e:
        if isinstance(e.code, str):
            alert("Another program is using the setup page's port. Quit it, or restart your Mac, "
                  "and open QBO Sole Close again." if "is in use" in e.code else e.code)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:   # a double-clicked app has nowhere else to show this
        alert(f"QBO Sole Close stopped: {type(e).__name__}: {e}")
