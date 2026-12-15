"""Render the README demo GIF from a short, deterministic terminal story."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "assets" / "docexec-demo.gif"
POSTER = ROOT / "assets" / "docexec-demo.png"

WIDTH = 1200
HEIGHT = 675
BG_TOP = (8, 15, 30)
BG_BOTTOM = (13, 37, 48)
PANEL = (15, 23, 42)
PANEL_BORDER = (51, 65, 85)
TEXT = (226, 232, 240)
MUTED = (148, 163, 184)
GREEN = (52, 211, 153)
RED = (248, 113, 113)
YELLOW = (250, 204, 21)
CYAN = (94, 234, 212)
BLUE = (96, 165, 250)


def font(name: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = {
        "mono": [
            Path("C:/Windows/Fonts/consola.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"),
        ],
        "mono_bold": [
            Path("C:/Windows/Fonts/consolab.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"),
        ],
        "ui": [
            Path("C:/Windows/Fonts/segoeui.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        ],
        "ui_bold": [
            Path("C:/Windows/Fonts/segoeuib.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ],
        "cjk": [
            Path("C:/Windows/Fonts/msyh.ttc"),
            Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        ],
    }
    for path in candidates[name]:
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


F_MONO_14 = font("mono", 14)
F_MONO_16 = font("mono", 16)
F_MONO_18 = font("mono", 18)
F_MONO_BOLD_18 = font("mono_bold", 18)
F_MONO_BOLD_22 = font("mono_bold", 22)
F_UI_15 = font("ui", 15)
F_UI_17 = font("ui", 17)
F_UI_BOLD_15 = font("ui_bold", 15)
F_UI_BOLD_17 = font("ui_bold", 17)
F_UI_BOLD_20 = font("ui_bold", 20)
F_UI_BOLD_28 = font("ui_bold", 28)
F_CJK_16 = font("cjk", 16)


def background() -> Image.Image:
    image = Image.new("RGB", (WIDTH, HEIGHT), BG_TOP)
    draw = ImageDraw.Draw(image)
    for y in range(HEIGHT):
        ratio = y / (HEIGHT - 1)
        color = tuple(round(BG_TOP[i] * (1 - ratio) + BG_BOTTOM[i] * ratio) for i in range(3))
        draw.line((0, y, WIDTH, y), fill=color)
    for x, y, radius, color in [
        (940, 80, 260, (16, 185, 129)),
        (120, 520, 220, (14, 116, 144)),
    ]:
        overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        overlay_draw = ImageDraw.Draw(overlay)
        overlay_draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=(*color, 28))
        image = Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB")
    return image


def rounded_panel(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], fill=PANEL) -> None:
    draw.rounded_rectangle(box, radius=18, fill=fill, outline=PANEL_BORDER, width=1)


def pill(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int],
    label: str,
    fill: tuple[int, int, int],
    text_fill: tuple[int, int, int] = TEXT,
) -> None:
    left, top = xy
    width = draw.textbbox((0, 0), label, font=F_UI_BOLD_15)[2] + 28
    draw.rounded_rectangle((left, top, left + width, top + 30), radius=15, fill=fill)
    draw.text((left + 14, top + 6), label, font=F_UI_BOLD_15, fill=text_fill)


def header(draw: ImageDraw.ImageDraw, scene: int) -> None:
    draw.rounded_rectangle((48, 38, 78, 68), radius=9, fill=(13, 148, 136))
    draw.line((56, 53, 62, 59, 71, 46), fill=(236, 254, 255), width=3, joint="curve")
    draw.text((91, 36), "docexec", font=F_UI_BOLD_28, fill=TEXT)
    draw.text(
        (92, 71),
        "Documentation commands, tested like code.",
        font=F_UI_15,
        fill=MUTED,
    )
    scene_labels = [
        "1  A README command drifts",
        "2  CI catches the broken command",
        "3  One-line fix",
        "4  Pull request ready",
    ]
    pill(draw, (875, 43), scene_labels[scene], (30, 41, 59), CYAN if scene < 3 else GREEN)


def code_panel(draw: ImageDraw.ImageDraw) -> tuple[int, int, int, int]:
    box = (48, 128, 606, 590)
    rounded_panel(draw, box)
    draw.rounded_rectangle((48, 128, 606, 174), radius=18, fill=(30, 41, 59))
    draw.rectangle((48, 158, 606, 174), fill=(30, 41, 59))
    draw.ellipse((68, 143, 80, 155), fill=RED)
    draw.ellipse((88, 143, 100, 155), fill=YELLOW)
    draw.ellipse((108, 143, 120, 155), fill=GREEN)
    draw.text((139, 139), "README.md", font=F_UI_BOLD_17, fill=TEXT)
    return box


def draw_code(
    draw: ImageDraw.ImageDraw,
    lines: list[tuple[str, tuple[int, int, int]]],
    top: int,
    *,
    show_numbers: bool = True,
) -> None:
    y = top
    for number, (line, color) in enumerate(lines, start=1):
        if show_numbers:
            draw.text((76, y), f"{number:>2}", font=F_MONO_14, fill=(71, 85, 105))
        draw.text((112, y), line, font=F_MONO_16, fill=color)
        y += 27


README_BROKEN = [
    ("# Demo CLI", (203, 213, 225)),
    ("", TEXT),
    ("Install the command, then try:", TEXT),
    ("", TEXT),
    ("```bash", (125, 211, 252)),
    ("python demo_cli.py --hlep", RED),
    ("```", (125, 211, 252)),
]

README_FIXED = [
    ("# Demo CLI", (203, 213, 225)),
    ("", TEXT),
    ("Install the command, then try:", TEXT),
    ("", TEXT),
    ("```bash", (125, 211, 252)),
    ("python demo_cli.py --help", GREEN),
    ("```", (125, 211, 252)),
]


def terminal_panel(draw: ImageDraw.ImageDraw) -> None:
    box = (630, 128, 1152, 590)
    rounded_panel(draw, box, fill=(5, 10, 20))
    draw.rounded_rectangle((630, 128, 1152, 174), radius=18, fill=(24, 33, 49))
    draw.rectangle((630, 158, 1152, 174), fill=(24, 33, 49))
    draw.text((658, 140), "TERMINAL", font=F_UI_BOLD_15, fill=MUTED)


def terminal_lines(
    draw: ImageDraw.ImageDraw,
    lines: list[tuple[str, tuple[int, int, int], str]],
    top: int = 193,
) -> None:
    y = top
    for text, color, family in lines:
        chosen = F_CJK_16 if family == "cjk" else F_MONO_16
        draw.text((658, y), text, font=chosen, fill=color)
        y += 25


FAILURE_LINES = [
    ("$ docexec check README.md", CYAN, "mono"),
    ("", TEXT, "mono"),
    ("docexec  0 passed  1 failed", RED, "mono"),
    ("", TEXT, "mono"),
    ("FAIL README.md:6", RED, "mono"),
    ("  expected exit code 0, got 2", MUTED, "mono"),
    ("  stdout missing 'usage: demo-cli'", MUTED, "mono"),
    ("", TEXT, "mono"),
    ("usage: demo-cli [-h]", TEXT, "mono"),
    ("demo-cli: error: unrecognized", RED, "mono"),
    ("arguments: --hlep", RED, "mono"),
]

PASS_LINES = [
    ("$ docexec check README.md", CYAN, "mono"),
    ("", TEXT, "mono"),
    ("docexec  1 passed  0 failed", GREEN, "mono"),
    ("", TEXT, "mono"),
    ("OK: 所有文档命令通过或跳过", GREEN, "cjk"),
    ("", TEXT, "mono"),
    ("GitHub check: docexec / docs", TEXT, "mono"),
    ("Conclusion: success", GREEN, "mono"),
]


def draw_scene_one(draw: ImageDraw.ImageDraw, frame: int) -> None:
    code_panel(draw)
    draw_code(draw, README_BROKEN, 192)
    draw.rounded_rectangle(
        (100, 192 + 5 * 27 - 5, 470, 192 + 5 * 27 + 23), radius=7, fill=(69, 10, 10)
    )
    draw.text(
        (112, 192 + 5 * 27), "python demo_cli.py --hlep", font=F_MONO_16, fill=(254, 202, 202)
    )
    draw.text((78, 540), "The parameter changed. The docs did not.", font=F_UI_17, fill=MUTED)
    terminal_panel(draw)
    terminal_lines(
        draw,
        [
            ("GitHub Actions / docexec", TEXT, "mono"),
            ("", TEXT, "mono"),
            ("pull_request #42", MUTED, "mono"),
            ("", TEXT, "mono"),
            ("Running documentation tests" + "." * (1 + frame % 3), YELLOW, "mono"),
        ],
    )


def draw_scene_two(draw: ImageDraw.ImageDraw, frame: int) -> None:
    code_panel(draw)
    draw_code(draw, README_BROKEN, 192)
    draw.rounded_rectangle(
        (100, 192 + 5 * 27 - 5, 470, 192 + 5 * 27 + 23), radius=7, fill=(69, 10, 10)
    )
    draw.text(
        (112, 192 + 5 * 27), "python demo_cli.py --hlep", font=F_MONO_16, fill=(254, 202, 202)
    )
    pill(draw, (78, 535), "PR blocked", (127, 29, 29), (254, 202, 202))
    terminal_panel(draw)
    visible = min(len(FAILURE_LINES), 3 + frame * 3)
    terminal_lines(draw, FAILURE_LINES[:visible])


def draw_scene_three(draw: ImageDraw.ImageDraw, frame: int) -> None:
    code_panel(draw)
    draw_code(draw, README_FIXED, 192)
    highlight = (69, 26, 3) if frame % 2 else (6, 78, 59)
    draw.rounded_rectangle(
        (100, 192 + 5 * 27 - 5, 470, 192 + 5 * 27 + 23), radius=7, fill=highlight
    )
    draw.text(
        (112, 192 + 5 * 27), "python demo_cli.py --help", font=F_MONO_16, fill=(167, 243, 208)
    )
    draw.text((78, 500), "- --hlep", font=F_MONO_18, fill=RED)
    draw.text((78, 535), "+ --help", font=F_MONO_18, fill=GREEN)
    terminal_panel(draw)
    terminal_lines(
        draw,
        [
            ("Editing README.md", TEXT, "mono"),
            ("", TEXT, "mono"),
            ("1 file changed", MUTED, "mono"),
            ("1 insertion(+), 1 deletion(-)", MUTED, "mono"),
            ("", TEXT, "mono"),
            ("Push update to pull request", CYAN, "mono"),
        ],
    )


def draw_scene_four(draw: ImageDraw.ImageDraw, frame: int) -> None:
    code_panel(draw)
    draw_code(draw, README_FIXED, 192)
    draw.rounded_rectangle(
        (100, 192 + 5 * 27 - 5, 470, 192 + 5 * 27 + 23), radius=7, fill=(6, 78, 59)
    )
    draw.text(
        (112, 192 + 5 * 27), "python demo_cli.py --help", font=F_MONO_16, fill=(167, 243, 208)
    )
    pill(draw, (78, 535), "Ready to merge", (6, 78, 59), (167, 243, 208))
    terminal_panel(draw)
    terminal_lines(draw, PASS_LINES)
    if frame >= 2:
        draw.rounded_rectangle(
            (658, 472, 1120, 548), radius=12, fill=(6, 78, 59), outline=(52, 211, 153)
        )
        draw.text(
            (684, 487), "Catch broken docs before merge.", font=F_UI_BOLD_20, fill=(236, 254, 255)
        )
        draw.text((684, 517), "github.com/emmy470/docexec", font=F_MONO_16, fill=(167, 243, 208))


def render_frame(frame: int) -> Image.Image:
    image = background()
    draw = ImageDraw.Draw(image)
    if frame < 4:
        scene = 0
        draw_scene_one(draw, frame)
    elif frame < 8:
        scene = 1
        draw_scene_two(draw, frame - 4)
    elif frame < 12:
        scene = 2
        draw_scene_three(draw, frame - 8)
    else:
        scene = 3
        draw_scene_four(draw, frame - 12)
    header(draw, scene)
    draw.text(
        (48, 632),
        "Synthetic demo. The failure and pass output come from the docexec CLI.",
        font=F_UI_15,
        fill=MUTED,
    )
    return image


def main() -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    frames = [render_frame(index) for index in range(16)]
    frames[14].save(POSTER, optimize=True)
    palette_frames = [
        frame.quantize(colors=128, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        for frame in frames
    ]
    palette_frames[0].save(
        OUTPUT,
        save_all=True,
        append_images=palette_frames[1:],
        duration=650,
        loop=0,
        optimize=True,
        disposal=2,
    )
    print(f"{OUTPUT.relative_to(ROOT)} {OUTPUT.stat().st_size} bytes")
    print(f"{POSTER.relative_to(ROOT)} {POSTER.stat().st_size} bytes")


if __name__ == "__main__":
    main()
