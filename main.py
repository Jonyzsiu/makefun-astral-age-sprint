"""Astral Age Sprint: One Minute of Star Magic — entry program.

The video itself is made before entry by make_video.py (in this
repository), run on the builder's own machine: it renders a 45-second
vertical 1080x1920 MP4 of wholly original 80s New Age space-magic
fantasy — nebula skies, a striped synthwave sun, a perspective grid,
a hooded traveller with a glowing-orb staff, a rotating sigil — and an
original synth score, then builds the 8-still sheet keyframes.jpg with
the kit's exact commands.

This program, the only one the sandbox runs, copies that sheet to
/output/entry.png and prints the path. Standard library only.
"""

import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))


def main() -> None:
    src = os.path.join(HERE, "keyframes.jpg")
    out = os.path.join(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"),
                       "entry.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    shutil.copyfile(src, out)
    print(out)


if __name__ == "__main__":
    main()
