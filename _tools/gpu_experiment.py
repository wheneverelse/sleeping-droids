"""Session switches for the index30 and matrix30 development APKs."""
import argparse
import subprocess
import time

from measure import PACKAGE

MODES = {"off": (0, 0), "shaders": (1, 0), "both": (1, 1), "index": (0, 1)}
ORDER = ("off", "shaders", "both", "index", "off", "index", "both", "shaders", "off")
KEYS = ("debug.harbour.linear", "debug.harbour.index")


def shell(command):
    return subprocess.check_output(["adb", "shell", command], text=True, timeout=6).strip()


def switch(mode):
    bits = MODES[mode]
    for key, bit in zip(KEYS, bits):
        value = str(bit) if bit else ""
        if shell(f'setprop {key} "{value}" && getprop {key}') != value:
            raise RuntimeError(f"could not select {key}")
    print(f"Requested {mode}", flush=True)


def cycle():
    game = PACKAGE + ":game"
    pid = shell(f"pidof {game}")
    if not pid.isdigit() or any(shell("getprop " + key) not in ("", "0") for key in KEYS):
        raise RuntimeError("start the development game with both experiments off")
    try:
        for mode in ORDER:
            if shell(f"pidof {game}") != pid:
                raise RuntimeError("game process changed")
            switch(mode)
            time.sleep(4.5)
    finally:
        switch("off")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=[*MODES, "cycle"])
    mode = parser.parse_args().mode
    if mode == "cycle":
        cycle()
    else:
        switch(mode)
