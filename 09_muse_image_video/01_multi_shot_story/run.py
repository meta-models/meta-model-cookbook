# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

"""Tell a 30-second story with consistent characters.

Makes a character sheet for Pip and one for Wren with Muse Image 2, then the whole
30-second story in one Muse Video 2 take from the two sheets. Writes everything to out/.

    MODEL_API_KEY="LLM|..." ./run.sh                   # the sheets and the 30-second take
    MODEL_API_KEY="LLM|..." ./run.sh --repair-from 22  # then a new ending from 22 s

--repair-from is the skill's review-and-repair step. Watch the take first. The repair
keeps the take up to that second, sends the 20 seconds before it as previous_video with
the same two sheets, regenerates the rest as a continuation, and joins the kept opening
and the new ending with ffmpeg. It reuses the sheets and the take already in out/; on an
empty out/ it makes them first.
"""

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from media_api import IMAGE_MODEL, VIDEO_MODEL, image, upload, video

HERE = Path(__file__).parent
OUT = HERE / "out"
FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
FPS = 24
TAKE_SECONDS = 30
TAIL_SECONDS = 20  # the skill: send about 20 seconds or less as previous_video

PIP_SHEET_PNG = OUT / "pip_sheet.png"
WREN_SHEET_PNG = OUT / "wren_sheet.png"
FILE_IDS = OUT / "file_ids.json"
TAKE = OUT / "pips_tea.mp4"
TAIL = OUT / "pips_tea_tail.mp4"
ENDING_MP4 = OUT / "pips_tea_ending.mp4"
REPAIRED = OUT / "pips_tea_repaired.mp4"

PIP_SHEET = (
    "Character sheet for a stop-motion animation puppet, photographed in a "
    "studio. Pip, a handmade felt hedgehog puppet about 20 cm (8 inches) "
    "tall, standing upright on two short legs: a round body covered in "
    "layered brown felt spines, a soft cream felt face and belly, small "
    "black bead eyes, a dark brown felt nose on a short pointed snout, "
    "small rounded felt ears, tiny cream felt paws, and a mustard-yellow "
    "knitted scarf wrapped once around the neck with two fringed ends "
    "hanging down the front. Visible stitching and felt fibers, handcrafted "
    "texture. Four views of the same puppet side by side on one sheet, "
    "evenly spaced, at the same scale and in the same soft, even studio "
    "light: a full-body front view, a full-body side view in profile facing "
    "left, a full-body back view, and a close-up head shot of the face. "
    "Plain warm off-white seamless background. No text or labels."
)

WREN_SHEET = (
    "Character sheet for a stop-motion animation puppet, photographed in a "
    "studio. Wren, a handmade felt sparrow puppet about 10 cm (4 inches) "
    "tall: a plump round body in warm brown felt with darker brown streaked "
    "wing feathers, a cream-white felt breast, a short pointed dark gray "
    "beak, small black bead eyes, thin dark wire legs with tiny "
    "felt-wrapped feet, a short fanned tail, and a red knitted bobble hat "
    "with a folded brim and a red pom-pom on top. Visible stitching and "
    "felt fibers, handcrafted texture. Four views of the same puppet side "
    "by side on one sheet, evenly spaced, at the same scale and in the same "
    "soft, even studio light: a full-body front view, a full-body side view "
    "in profile facing left, a full-body back view, and a close-up head "
    "shot of the face. Plain warm off-white seamless background. No text or "
    "labels."
)

STORY = (
    "Stop-motion animation of handmade felt puppets on a miniature set, "
    "with the slightly stepped motion and the tactile felt and knit "
    "textures of real stop-motion. No speech. No music. Only soft natural "
    "sounds: wind, crunching snow, a door bell, a kettle and tea pouring.\n\n"
    "Pip from @Image1, a felt hedgehog puppet in a mustard knitted scarf, "
    "opens a tiny tea shop on a snowy street at dawn. The sign above the "
    'door reads "PIP\'S TEA", and Pip turns the door sign to "OPEN". Pip '
    "spots Wren from @Image2, a felt sparrow puppet in a red bobble hat, on "
    "the frosty window ledge, brings it inside and pours it the first cup "
    "of the day.\n\n"
    "Shot by shot:\n"
    "1. Wide shot of a snowy miniature street at dawn, pink and gold light, "
    "snow falling gently. The tiny tea shop has a green wooden door with a "
    "glass pane, a frosty front window with a snowy ledge, and a painted "
    'wooden sign above the door that reads exactly "PIP\'S TEA". Pip opens '
    "the door from inside and steps onto the doorstep.\n"
    "2. Close shot of the door: a small sign hanging on the door reads "
    '"CLOSED". Pip turns it around so that it reads "OPEN".\n'
    "3. Pip looks along the shopfront and spots Wren, sitting on the frosty "
    "window ledge, fluffed up against the cold.\n"
    "4. Pip gently scoops Wren up in both paws and carries it inside "
    "through the door.\n"
    "5. Inside the warm, cozy tea shop, Wren sits on the wooden counter "
    "next to a tiny teacup. Pip lifts a small teapot and pours steaming tea "
    "into the cup, the first cup of the day. Wren looks up at Pip.\n\n"
    "All lettering is already painted before the first shot and stays "
    "unchanged through every camera move: the sign above the door reads "
    'exactly "PIP\'S TEA" on one line, and the door sign reads exactly '
    '"OPEN" after Pip turns it. The window glass and the walls are blank.\n\n'
    "Pip is about 20 cm (8 inches) tall and Wren about 10 cm (4 inches) "
    "tall. Pip wears the mustard knitted scarf and Wren wears the red "
    "bobble hat in every shot.\n\n"
    "References:\n"
    "@Image1: character sheet of Pip, the felt hedgehog puppet.\n"
    "@Image2: character sheet of Wren, the felt sparrow puppet."
)

# The new ending for a cut at 22 s, as Pip carries Wren in through the door. For a
# cut at another point, describe what happens from there on.
ENDING = (
    "Hard cut to inside the warm, cozy tea shop, after Pip has carried Wren "
    "in through the door in the previous video. Wren from @Image2, a felt "
    "sparrow puppet in a red bobble hat, sits on the wooden counter next to "
    "a tiny teacup. Pip from @Image1, a felt hedgehog puppet in a mustard "
    "knitted scarf, lifts a small teapot and pours steaming tea into the "
    "cup, the first cup of the day. Wren looks up at Pip.\n\n"
    "Stop-motion animation of handmade felt puppets on a miniature set, "
    "with the slightly stepped motion and the tactile felt and knit "
    "textures of real stop-motion. No speech. No music. Only soft natural "
    "sounds: a kettle and tea pouring.\n\n"
    "Pip is about 20 cm (8 inches) tall and Wren about 10 cm (4 inches) "
    "tall. Pip wears the mustard knitted scarf and Wren wears the red "
    "bobble hat in every shot.\n\n"
    "References:\n"
    "@Image1: character sheet of Pip, the felt hedgehog puppet.\n"
    "@Image2: character sheet of Wren, the felt sparrow puppet."
)


def sheet_refs(ids):
    """The two sheets as video references, by file id: Pip is @Image1, Wren @Image2."""
    return [{"file_id": ids["pip_sheet"]}, {"file_id": ids["wren_sheet"]}]


def upload_sheets(pip_sheet, wren_sheet):
    """Upload both sheets once and keep their ids, so the repair can pass the same files."""
    ids = {"pip_sheet": upload(pip_sheet), "wren_sheet": upload(wren_sheet)}
    FILE_IDS.write_text(json.dumps(ids, indent=2) + "\n")
    print(f"uploaded the sheets as {ids['pip_sheet']} and {ids['wren_sheet']}")
    return ids


def sheets_and_take():
    """Steps 1 to 5: the two character sheets, their uploads and the 30-second take."""
    # 1-2. One character sheet per puppet: four views, an explicit size, no labels.
    pip_sheet = image(
        {
            "model": IMAGE_MODEL,
            "prompt": PIP_SHEET,
            "size": "2048x1152",
            "output_format": "png",
        },
        PIP_SHEET_PNG,
    )
    wren_sheet = image(
        {
            "model": IMAGE_MODEL,
            "prompt": WREN_SHEET,
            "size": "2048x1152",
            "output_format": "png",
        },
        WREN_SHEET_PNG,
    )

    # 3-4. Upload both sheets; the video requests pass them by file id.
    ids = upload_sheets(pip_sheet, wren_sheet)

    # 5. The whole story in one 30-second take, from the two sheets.
    video(
        {
            "model": VIDEO_MODEL,
            "prompt": STORY,
            "reference_images": sheet_refs(ids),
            "duration": 30,
            "ratio": "16:9",
        },
        TAKE,
    )
    return ids


def sheets_and_take_from_out():
    """The sheet ids for the take already in out/, or a new take if there is none."""
    if not (TAKE.exists() and PIP_SHEET_PNG.exists() and WREN_SHEET_PNG.exists()):
        return sheets_and_take()
    print(f"repairing {TAKE.name} with the sheets in out/ (delete out/ to start over)")
    if FILE_IDS.exists():
        return json.loads(FILE_IDS.read_text())
    return upload_sheets(PIP_SHEET_PNG, WREN_SHEET_PNG)


def num(x):
    """A number for an ffmpeg filter: 2.0 -> "2", 21.99 -> "21.99"."""
    return f"{x:.10g}"


def encode(crf):
    """H.264 and AAC at 24 fps, labelled with the color tags of the clips the API returns."""
    return (
        f"-c:v libx264 -preset slow -crf {crf} -pix_fmt yuv420p -r {FPS} "
        "-colorspace smpte170m -color_primaries bt709 -color_trc bt709 "
        "-color_range tv -c:a aac -b:a 256k -ac 2 -ar 48000 -movflags +faststart"
    ).split()


def ffmpeg(*args):
    try:
        subprocess.run([FFMPEG, "-v", "error", "-y", *map(str, args)], check=True)
    except (OSError, subprocess.CalledProcessError) as e:
        sys.exit(f"ffmpeg failed: {e}")


def cut_tail(start, end):
    """Frames start to end - 1 of the take, with the sound from the first frame."""
    ffmpeg(
        "-i",
        TAKE,
        "-filter_complex",
        f"[0:v]trim=start_frame={start}:end_frame={end},setpts=PTS-STARTPTS[v];"
        f"[0:a]atrim=start={num(start / FPS)}:end={num(end / FPS)},"
        "asetpts=PTS-STARTPTS[a]",
        "-map",
        "[v]",
        "-map",
        "[a]",
        *encode(12),
        TAIL,
    )
    print(f"saved {TAIL} (seconds {num(start / FPS)} to {num(end / FPS)} of the take)")


def join(end, duration, gain_db):
    """The first `end` frames of the take, then the new ending, encoded once.

    The new ending's sound is changed by gain_db, and 10 ms fades meet at the cut.
    """
    cut = end / FPS
    ffmpeg(
        "-i",
        TAKE,
        "-i",
        ENDING_MP4,
        "-filter_complex",
        f"[0:v]trim=start_frame=0:end_frame={end},setpts=PTS-STARTPTS[v0];"
        "[1:v]setpts=PTS-STARTPTS[v1];"
        f"[0:a]atrim=start=0:end={num(cut)},asetpts=PTS-STARTPTS,"
        f"afade=t=out:st={num(cut - 0.01)}:d=0.01[a0];"
        f"[1:a]atrim=start=0:end={duration},asetpts=PTS-STARTPTS,"
        f"volume={num(gain_db)}dB,afade=t=in:st=0:d=0.01[a1];"
        "[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]",
        "-map",
        "[v]",
        "-map",
        "[a]",
        *encode(14),
        REPAIRED,
    )
    print(f"saved {REPAIRED}")
    summary(REPAIRED)


def summary(path):
    """Print a film's length, frame size, frame rate and whether it has sound."""
    log = subprocess.run(
        [FFMPEG, "-hide_banner", "-i", str(path)], capture_output=True, text=True
    ).stderr
    dur = re.search(r"Duration: (\d+):(\d+):([\d.]+)", log)
    seconds = int(dur[1]) * 3600 + int(dur[2]) * 60 + float(dur[3]) if dur else 0.0
    video = re.search(r"Video: .*", log)
    size = re.search(r", (\d{2,5})x(\d{2,5})", video[0]) if video else None
    fps = re.search(r", ([\d.]+) fps", video[0]) if video else None
    picture = f"{size[1]}x{size[2]}" if size else "no picture"
    rate = f"{fps[1]} fps" if fps else "unknown frame rate"
    sound = "with sound" if "Audio:" in log else "no sound"
    print(f"{path.name}: {seconds:.1f} s, {picture}, {rate}, {sound}")


def repair(seconds, gain_db):
    """Keep the take up to `seconds`, regenerate the rest as a continuation, join them."""
    ids = sheets_and_take_from_out()
    end = round(seconds * FPS)  # frames kept from the take: 528 for 22 s
    frames = min(end, TAIL_SECONDS * FPS) // 8 * 8  # whole 8-frame groups
    start = end - frames  # 48 for 22 s: the tail is seconds 2 to 22
    duration = math.ceil(TAKE_SECONDS - end / FPS)  # 8 s for 22 s

    # 6. The tail to continue from: the end of the kept opening, at most 20 seconds.
    cut_tail(start, end)
    tail_id = upload(TAIL)

    # 7. The new ending, a continuation of the tail, with the same two sheets.
    video(
        {
            "model": VIDEO_MODEL,
            "prompt": ENDING,
            "previous_video": {"file_id": tail_id},
            "reference_images": sheet_refs(ids),
            "duration": duration,
            "ratio": "16:9",
        },
        ENDING_MP4,
    )

    # 8. The kept opening and the new ending, joined into one film.
    join(end, duration, gain_db)


def main():
    parser = argparse.ArgumentParser(
        description="Pip's Tea: two character sheets, then a 30-second story in one take"
    )
    parser.add_argument(
        "--repair-from",
        type=float,
        metavar="SECONDS",
        help="keep the take in out/ up to this second and regenerate the rest as a "
        "continuation (the reference run used 22)",
    )
    parser.add_argument(
        "--ending-gain",
        type=float,
        default=-3.4,
        metavar="DB",
        help="volume change for the new ending's sound, to keep the loudness even "
        "across the cut (default: -3.4, as in the reference run)",
    )
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)

    if args.repair_from is None:
        sheets_and_take()
        print(
            "Watch the take. To regenerate its ending: ./run.sh --repair-from SECONDS"
        )
        return
    if not 1 <= args.repair_from <= TAKE_SECONDS - 4:
        sys.exit(f"--repair-from must be between 1 and {TAKE_SECONDS - 4} seconds")
    if shutil.which(FFMPEG) is None:
        sys.exit(f"ffmpeg not found ({FFMPEG}): install ffmpeg or set FFMPEG")
    repair(args.repair_from, args.ending_gain)


if __name__ == "__main__":
    main()
