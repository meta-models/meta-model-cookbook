# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

"""Animate an explainer, stage by stage: moka pot vs. siphon.

Draws the four stages with Muse Image 2 (stage 1 is a generation, each later stage an edit of
the one before), then animates through them in one 20-second Muse Video 2 take. Writes
everything to out/.

    MODEL_API_KEY="LLM|..." ./run.sh                    # the stages and the 20-second take
    MODEL_API_KEY="LLM|..." ./run.sh --repair-from 15   # keep 15 s, regenerate the last 5 s

--repair-from SECONDS is the video generation skill's review-and-repair step. It keeps the
first SECONDS of the take in out/ (making the take first if out/ has none), uploads them,
generates the rest as a continuation with previous_video, and joins the two with ffmpeg
(the FFMPEG environment variable, default "ffmpeg").
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from media_api import IMAGE_MODEL, VIDEO_MODEL, image, ref, upload, video

OUT = Path(__file__).parent / "out"
FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
SECONDS = 20  # length of the take
FPS = 24  # the take's frame rate: one second is three whole 8-frame groups
TAKE = OUT / "moka_vs_siphon.mp4"
OPENING = OUT / "opening.mp4"
CONTINUED = OUT / "continuation.mp4"
REPAIRED = OUT / "moka_vs_siphon_repaired.mp4"

# ffmpeg output settings for the kept opening and the joined clip: H.264 and AAC at 24 fps,
# labelled with the same color standard as the take, so the join keeps its color.
ENCODE_OPTIONS = {
    "-c:v": "libx264",
    "-preset": "slow",
    "-pix_fmt": "yuv420p",
    "-r": "24",
    "-colorspace": "smpte170m",
    "-color_primaries": "bt709",
    "-color_trc": "bt709",
    "-color_range": "tv",
    "-c:a": "aac",
    "-b:a": "192k",
    "-ac": "2",
    "-ar": "48000",
    "-movflags": "+faststart",
}
ENCODE = [arg for option in ENCODE_OPTIONS.items() for arg in option]

# Stage 1, the start: a generation.
STAGE_1 = (
    "A clean split-screen technical explainer illustration on a plain light "
    "warm-gray background, divided down the middle by a thin vertical white "
    "line. Realistic, softly lit cutaway-diagram style, viewed straight from "
    "the front at eye level; both devices are the same height and stand at "
    "the same level, each on its own small black gas burner with a ring of "
    "blue flames under it.\n\n"
    "Left half: an aluminum octagonal moka pot in a vertical cutaway, with "
    "its front half cut away so the inside is visible. From bottom to top: "
    "the bottom water chamber filled with clear water up to just below the "
    "brass safety valve; the funnel-shaped metal filter basket seated in the "
    "neck of the water chamber, filled level to its rim with dark ground "
    "coffee, its narrow tube reaching down into the water; directly on top of "
    "the basket, the solid metal floor of the top collecting chamber with a "
    "round perforated metal filter plate pressed onto the coffee, so the "
    "coffee is fully enclosed between the two halves; and the top collecting "
    "chamber, still empty, with the hollow central column rising from the "
    "middle of its floor to just below the lid and open at its top. The cut "
    "edges of the metal walls show as thin clean cross-sections.\n\n"
    "Right half: a glass siphon coffee maker in a slim metal stand: a round "
    "glass lower flask filled with clear water; the tall glass upper funnel "
    "seated in the flask's neck, its long glass tube reaching down into the "
    "water to near the bottom of the flask; a glass filter seated at the "
    "bottom of the upper funnel, over the top of the tube; and a small heap "
    "of dry ground coffee resting on the glass filter in the otherwise empty "
    "upper funnel.\n\n"
    "Six labels in large, clean dark-gray sans-serif type, each with a thin "
    "straight leader line ending in a small dot on its part. On the left, in "
    'the empty space left of the moka pot, from top to bottom: "Collecting '
    'chamber" pointing to the top collecting chamber, "Filter basket" '
    'pointing to the filter basket, "Water chamber" pointing to the bottom '
    "water chamber. On the right, in the empty space right of the siphon, "
    'from top to bottom: "Upper funnel" pointing to the upper funnel, "Glass '
    'filter" pointing to the glass filter, "Lower flask" pointing to the '
    "lower flask. These six labels are the only text; everything else, "
    "including the background, the burners and the devices, carries no "
    "writing, numbers or logos."
)

# Stage 2, an edit of stage 1: water rising in both brewers.
STAGE_2 = (
    "The same explainer illustration a little later in both brewing "
    "processes. Change only the liquids, as follows. Left, moka pot: the "
    "water level in the bottom water chamber has dropped to about one third "
    "of the chamber; the ground coffee in the filter basket is now dark and "
    "wet; dark brown coffee bubbles up out of the side opening near the top "
    "of the hollow central column and runs down the outside of the column "
    "into the top collecting chamber, which is about one third full of dark "
    "brown coffee with a thin light-brown crema. The space between the top of "
    "the column and the lid is clear and empty. Right, siphon: almost all of "
    "the water has risen up through the glass tube into the upper funnel, "
    "where it has mixed with the ground coffee into a dark brown brew that "
    "fills the funnel about two thirds of the way, with a thin layer of "
    "light-brown foam on top; the lower flask now holds only a shallow layer "
    "of clear water below the end of the tube, with small bubbles rising from "
    "the tube's tip. Both burners still burn with blue flames. Keep the two "
    "devices, the gas burners, the divider line, the background, the camera "
    'view and all six labels ("Collecting chamber", "Filter basket", "Water '
    'chamber", "Upper funnel", "Glass filter", "Lower flask") with their '
    "leader lines exactly as they are."
)

# Stage 3, an edit of stage 2: the siphon's burner is off.
STAGE_3 = (
    "The same explainer illustration a little later in both brewing "
    "processes. Change only the liquids and the right burner, as follows. "
    "Left, moka pot: the top collecting chamber is now about two thirds full "
    "of dark brown coffee with a light-brown crema; the coffee surface stays "
    "below the top of the hollow central column, whose upper part still rises "
    "clearly above the coffee, and a last trickle of coffee runs out of the "
    "side opening near the top of the column; and the bottom water chamber "
    "holds only a shallow layer of water at its very bottom. The left burner "
    "still burns with blue flames. Right, siphon: the right gas burner is "
    "switched off, its burner head dark with no flame. The coffee is being "
    "drawn back down through the glass filter: the brew in the upper funnel "
    "has sunk to about half its previous level, and dark brown coffee streams "
    "out of the bottom end of the glass tube into the lower flask, which is "
    "now about half full of dark brown coffee. Keep the two devices, the gas "
    "burners, the divider line, the background, the camera view and all six "
    'labels ("Collecting chamber", "Filter basket", "Water chamber", "Upper '
    'funnel", "Glass filter", "Lower flask") with their leader lines exactly '
    "as they are."
)

# Stage 4, first edit (of stage 3): the end of both brews.
STAGE_4_DRAFT = (
    "The same explainer illustration at the end of both brewing processes. "
    "Change only the liquids, as follows. Left, moka pot: unchanged, the top "
    "collecting chamber stays about two thirds full of dark brown coffee "
    "below the top of the central column, and the bottom water chamber nearly "
    "empty; the left burner still burns with blue flames. Right, siphon: the "
    "burner stays off with no flame. All of the coffee has been drawn down "
    "into the lower flask, which is now filled with dark brown coffee to the "
    "same level the clear water had at the start; the upper funnel is empty "
    "except for a low dome of spent wet coffee grounds resting on the glass "
    "filter. Keep the two devices, the gas burners, the divider line, the "
    'background, the camera view and all six labels ("Collecting chamber", '
    '"Filter basket", "Water chamber", "Upper funnel", "Glass filter", "Lower '
    'flask") with their leader lines exactly as they are.'
)

# Stage 4, second edit (of the first): the moka pot's final levels.
STAGE_4 = (
    "Change only the moka pot on the left: raise the dark brown coffee in the "
    "top collecting chamber a little, to about 60 percent full; the upper "
    "part of the hollow central column, including its side opening, still "
    "stands well above the light-brown crema surface; and make the bottom "
    "water chamber hold only a thin clear layer of water over a clean, bright "
    "aluminum floor with clean walls. The left burner still burns with blue "
    "flames. Keep the two devices, the gas burners, the divider line, the "
    'background, the camera view and all six labels ("Collecting chamber", '
    '"Filter basket", "Water chamber", "Upper funnel", "Glass filter", "Lower '
    'flask") with their leader lines exactly as they are. The siphon on the '
    "right stays exactly as it is."
)

# The 20-second take through stages 1 to 4 (@Image1 to @Image4).
TAKE_PROMPT = (
    "A 20-second split-screen explainer animation with no speech and no "
    "music, one continuous shot with no cuts and a locked-off static camera. "
    "It animates between the four stage drawings in order: it starts exactly "
    "on the stage drawing in @Image1, passes through the stage drawing in "
    "@Image2 at about 8 seconds and the stage drawing in @Image3 at about 15 "
    "seconds, and ends on the stage drawing in @Image4. All four drawings "
    "show the same scene: a cutaway aluminum moka pot on a gas burner in the "
    "left half and a glass siphon coffee maker on a gas burner in the right "
    "half, divided by a thin vertical white line, on a plain light warm-gray "
    "background. The devices, the burners, the layout and the labels stay "
    "exactly as drawn; only the liquids, the bubbles and the right burner's "
    "flame change.\n\n"
    "Left, moka pot: the left burner under the moka pot keeps burning with "
    "blue flames from the first frame to the last. From 0 to 3 seconds the "
    "water in the bottom water chamber heats and small bubbles form. From 3 "
    "seconds, steam pressure pushes the water up through the coffee and the "
    "central column into the top chamber: the water goes up the filter "
    "basket's tube and through the ground coffee, which stays packed in the "
    "filter basket and darkens, and dark brown coffee bubbles out of the side "
    "opening near the top of the hollow central column and runs down into the "
    "top collecting chamber. The water level in the bottom water chamber "
    "falls steadily: about one third full at 8 seconds, a shallow layer at 15 "
    "seconds, a thin layer over the bare floor at 20 seconds. At the same "
    "time the coffee level in the top collecting chamber rises steadily: "
    "about one third full at 8 seconds, about half full at 15 seconds and "
    "about 60 percent full at 20 seconds, with the top of the column always "
    "standing above the coffee. Throughout the clip the water in the bottom "
    "chamber only goes down and the coffee in the top chamber only goes up.\n\n"
    "Right, siphon: from 0 to 3 seconds the water in the lower flask heats "
    "over the blue flame and starts to bubble. From 3 to 8 seconds the water "
    "rises up through the glass tube into the upper funnel, the level in the "
    "lower flask falling as the funnel fills, and the water soaks the ground "
    "coffee and turns dark brown. From 8 to 12 seconds the coffee brews in "
    "the upper funnel, gently bubbling under a light-brown foam, while a "
    "shallow layer of water stays in the flask below the end of the tube. At "
    "12 seconds the right burner under the siphon switches off and its blue "
    "flame goes out; it is the only burner that goes out. From 12 to 20 "
    "seconds the coffee is pulled back down through the glass filter and the "
    "tube into the lower flask: the level in the upper funnel sinks while "
    "dark brown coffee streams out of the bottom end of the tube and the "
    "lower flask fills up, leaving a low dome of spent coffee grounds on the "
    "glass filter.\n\n"
    "Labels: six labels in dark-gray sans-serif type with thin leader lines, "
    "already printed on the background before the shot begins and unchanged "
    "throughout. On the left, from top to bottom, they read exactly "
    '"Collecting chamber", "Filter basket" and "Water chamber"; on the right, '
    'from top to bottom, "Upper funnel", "Glass filter" and "Lower flask". '
    "The background, the devices and the burners carry no other writing.\n\n"
    "Sound: only the soft hiss of the gas flames, the bubbling and gurgling "
    "of the liquids, and a click as the right burner switches off. No speech, "
    "no music.\n\n"
    "References: @Image1 is stage 1 and the first frame; @Image2 is stage 2, "
    "at about 8 seconds; @Image3 is stage 3, at about 15 seconds; @Image4 is "
    "stage 4 and the last frame."
)

# --repair-from: the rest of the clip as a continuation of the kept opening. {seconds}
# is filled in with the seconds left (5 for --repair-from 15).
CONTINUATION = (
    "Continue the previous video as one continuous shot with no cuts, with "
    "the same locked-off static camera and the same split-screen layout, no "
    "speech and no music. These are the last {seconds} seconds of the "
    "explainer, and they end on the stage drawing in @Image1.\n\n"
    "Left, moka pot: the left burner under the moka pot keeps burning with "
    "blue flames to the last frame. Steam pressure pushes the last of the "
    "water up through the coffee and the central column into the top chamber: "
    "a last gentle sputter of coffee comes out of the side opening near the "
    "top of the hollow central column and runs down into the top collecting "
    "chamber, whose coffee level rises slightly to about 60 percent full, "
    "with the top of the column standing above the coffee. The bottom water "
    "chamber ends with only a thin layer of water over its bare floor. The "
    "coffee in the top chamber stays in the top chamber.\n\n"
    "Right, siphon: the right burner under the siphon stays off. The coffee "
    "keeps being pulled back down through the glass filter and the tube into "
    "the lower flask: the level in the upper funnel sinks until the funnel is "
    "empty, while dark brown coffee streams out of the bottom end of the tube "
    "and the lower flask fills up. A low dome of spent coffee grounds is left "
    "on the glass filter, inside the clear glass upper funnel, which stays in "
    "place on top of the flask.\n\n"
    "Labels: the six labels in dark-gray sans-serif type with thin leader "
    "lines stay exactly as they are, unchanged to the last frame. On the "
    'left, from top to bottom, they read exactly "Collecting chamber", '
    '"Filter basket" and "Water chamber"; on the right, from top to bottom, '
    '"Upper funnel", "Glass filter" and "Lower flask". The background, the '
    "devices and the burners carry no other writing.\n\n"
    "Sound: only the soft hiss of the left gas flame and the gurgling of the "
    "liquids. No speech, no music.\n\n"
    "References: @Image1 is the final stage drawing and the last frame."
)


def stage(prompt, name, source=None):
    """Draw one stage at the clip's 16:9 size: a generation, or an edit of `source`."""
    body = {"model": IMAGE_MODEL, "prompt": prompt}
    if source:
        body["images"] = [ref(source)]
    body["size"] = "1280x720"
    body["output_format"] = "png"
    return image(body, OUT / name)


def encode(clips, graph, crf, out):
    """Run an ffmpeg filter graph over `clips` and encode its [v] and [a] outputs once."""
    inputs = [arg for clip in clips for arg in ("-i", str(clip))]
    cmd = [FFMPEG, "-hide_banner", "-loglevel", "error", "-y", *inputs]
    cmd += ["-filter_complex", graph, "-map", "[v]", "-map", "[a]", "-crf", str(crf)]
    subprocess.run([*cmd, *ENCODE, str(out)], check=True)


def sample_rate(path):
    """The audio sample rate of a clip, read from `ffmpeg -i` (which prints it on stderr)."""
    cmd = [FFMPEG, "-hide_banner", "-i", str(path)]
    info = subprocess.run(cmd, check=False, capture_output=True, text=True).stderr
    found = re.search(r"Audio: .*?(\d+) Hz", info)
    if not found:
        sys.exit(f"{path.name} has no audio track; the continuation needs one")
    return int(found[1])


def make_take():
    """Draw the four stages, then animate through them in one 20-second take."""
    # Stage 1 is a generation; each later stage is an edit of the stage before, so all of
    # them show the same devices, labels and layout.
    stage1 = stage(STAGE_1, "stage1_start.png")
    stage2 = stage(STAGE_2, "stage2_rising.png", stage1)
    stage3 = stage(STAGE_3, "stage3_burner_off.png", stage2)
    # Stage 4 takes two edits: the end of both brews, then the moka pot's final levels.
    draft = stage(STAGE_4_DRAFT, "stage4_draft.png", stage3)
    stage4 = stage(STAGE_4, "stage4_end.png", draft)

    # One take: the prompt names the stages @Image1 to @Image4, in the order sent.
    video(
        {
            "model": VIDEO_MODEL,
            "prompt": TAKE_PROMPT,
            "reference_images": [ref(s) for s in (stage1, stage2, stage3, stage4)],
            "duration": SECONDS,
            "ratio": "16:9",
        },
        TAKE,
    )


def repair(cut):
    """Keep the take's first `cut` seconds and regenerate the rest as a continuation."""
    rest = SECONDS - cut
    samples = cut * sample_rate(TAKE)

    def kept(v, a):
        """The take's first `cut` seconds: whole 8-frame groups, and the sound with them."""
        return (
            f"[0:v]trim=end_frame={cut * FPS},setpts=PTS-STARTPTS[{v}];"
            f"[0:a]atrim=end_sample={samples},asetpts=PTS-STARTPTS[{a}]"
        )

    # The kept opening at 24 fps and 1280x720, with sound from the first frame, uploaded to
    # pass as previous_video.
    encode([TAKE], kept("v", "a"), 12, OPENING)
    file_id = upload(OPENING)
    print(f"uploaded {OPENING.name} as {file_id}")

    # The rest of the clip, continuing the opening and ending on stage 4.
    video(
        {
            "model": VIDEO_MODEL,
            "prompt": CONTINUATION.format(seconds=rest),
            "reference_images": [ref(OUT / "stage4_end.png")],
            "previous_video": {"file_id": file_id},
            "duration": rest,
            "ratio": "16:9",
        },
        CONTINUED,
    )

    # Join the take's first `cut` seconds (straight from the download, not the uploaded
    # copy) and the continuation, encoding once.
    new = "[1:v]setpts=PTS-STARTPTS[v1];[1:a]asetpts=PTS-STARTPTS[a1]"
    concat = "[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]"
    encode([TAKE, CONTINUED], f"{kept('v0', 'a0')};{new};{concat}", 14, REPAIRED)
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


def main():
    parser = argparse.ArgumentParser(description="Animate an explainer, stage by stage")
    parser.add_argument(
        "--repair-from",
        type=int,
        metavar="SECONDS",
        help="keep the take's first SECONDS (4 to 16) and regenerate the rest as a "
        "continuation; uses the take already in out/ if there is one",
    )
    cut = parser.parse_args().repair_from
    if cut is not None:
        if not 4 <= cut <= SECONDS - 4:
            parser.error(
                "--repair-from takes whole seconds from 4 to 16, so that the kept "
                "opening and the continuation are each at least 4 seconds long"
            )
        if shutil.which(FFMPEG) is None:
            sys.exit(f"ffmpeg not found ({FFMPEG}): install ffmpeg or set FFMPEG")
    OUT.mkdir(exist_ok=True)

    if cut is not None and TAKE.exists() and (OUT / "stage4_end.png").exists():
        print(f"Repairing the take already in out/ ({TAKE.name})")
    else:
        make_take()
    if cut is None:
        print(
            f"Review {TAKE.name}. To regenerate its end, run: ./run.sh --repair-from SECONDS"
        )
    else:
        repair(cut)


if __name__ == "__main__":
    main()
