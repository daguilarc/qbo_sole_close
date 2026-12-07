"""Read, write and delete items in the macOS Keychain with /usr/bin/security.

A secret is never put on a command line, where other programs can list it (`ps`).
Reading and deleting name only the item. Writing sends the `add-generic-password`
command to `security -i` on its standard input.

An item is found by its service and account. This program keeps its items under
service `qbo_sole_close.<environment>` so sandbox and production never share one.
"""
import subprocess

SECURITY = "/usr/bin/security"
SERVICE_PREFIX = "qbo_sole_close"
NOT_FOUND = 44      # security's exit code for "no such item"
TIMEOUT = 120       # seconds; a Keychain prompt left unanswered must not hang the program


class KeychainError(Exception):
    """The Keychain could not be used. The text never contains a secret."""


def service_for(environment):
    return f"{SERVICE_PREFIX}.{environment}"


def _run(args, stdin=None):
    try:
        return subprocess.run([SECURITY, *args], input=stdin, capture_output=True, text=True,
                              timeout=TIMEOUT)
    except FileNotFoundError:
        raise KeychainError("The macOS Keychain is not available here (no /usr/bin/security).") from None
    except subprocess.TimeoutExpired:
        raise KeychainError("The macOS Keychain did not answer. Unlock it or answer its prompt, "
                            "then try again.") from None


def _quote(text):
    """`text` as one double-quoted word of `security -i`'s command line."""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def read(service, account):
    """The item's text, or None when there is no such item."""
    done = _run(["find-generic-password", "-s", service, "-a", account, "-w"])
    if done.returncode == NOT_FOUND:
        return None
    if done.returncode != 0:
        raise KeychainError(f"Could not read {service} / {account} from the Keychain "
                            f"(security exit {done.returncode}).")
    return done.stdout.removesuffix("\n")


def write(service, account, value):
    """Create the item, or replace it. `value` is text without line breaks or control characters."""
    if not value or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise KeychainError("A Keychain value must be text with no line breaks or control characters.")
    command = (f"add-generic-password -U -s {_quote(service)} -a {_quote(account)} -w {_quote(value)}\n")
    done = _run(["-i"], stdin=command)
    if done.returncode != 0:
        raise KeychainError(f"Could not save {service} / {account} to the Keychain "
                            f"(security exit {done.returncode}).")


def delete(service, account):
    """Remove the item; True if there was one."""
    done = _run(["delete-generic-password", "-s", service, "-a", account])
    if done.returncode == NOT_FOUND:
        return False
    if done.returncode != 0:
        raise KeychainError(f"Could not delete {service} / {account} from the Keychain "
                            f"(security exit {done.returncode}).")
    return True
