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
MAX_LINE = 4097     # longest `security -i` line, newline included, measured on macOS (4098 fails, exit 1)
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


def _command(service, account, value):
    return f"add-generic-password -U -s {_quote(service)} -a {_quote(account)} -w {_quote(value)}\n"


def value_problem(service, account, value):
    """Why the Keychain cannot hold `value` exactly as given, or "" when it can. The Keychain hands
    back anything outside printable ASCII as hex, and `security -i` refuses a line over MAX_LINE."""
    if not value:
        return "A Keychain value cannot be empty."
    if any(not 32 <= ord(c) <= 126 for c in value):
        return ("Use only plain letters, digits, spaces and punctuation (no accents, other special "
                "characters or line breaks): the Keychain would give back something different.")
    room = MAX_LINE - len(_command(service, account, ""))
    if len(value) > room:
        return f"That value is too long for the Keychain ({len(value)} characters; at most {room})."
    return ""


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
    """Create the item, or replace it. `value` must pass value_problem: it is never stored changed or cut short."""
    problem = value_problem(service, account, value)
    if problem:
        raise KeychainError(problem)
    done = _run(["-i"], stdin=_command(service, account, value))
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
