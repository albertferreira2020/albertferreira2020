"""Render the public GitHub contributions calendar as a looping GIF."""

from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path
import math
import re
from urllib.request import Request, urlopen

from PIL import Image, ImageDraw, ImageFilter, ImageFont


USERNAME = "albertferreira2020"
URL = f"https://github.com/users/{USERNAME}/contributions"
OUTPUT = Path(__file__).resolve().parents[1] / "assets" / "activity.gif"
PALETTE = ("#17262f", "#154d3b", "#21774f", "#2ca96a", "#64e9a0")
WIDTH, HEIGHT = 1000, 285


class ContributionParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}
        self.heading = ""
        self.inside_heading = False

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "h2" and attributes.get("id") == "js-contribution-activity-description":
            self.inside_heading = True
        if tag == "td" and "data-date" in attributes and "data-level" in attributes:
            self.days[date.fromisoformat(attributes["data-date"])] = int(attributes["data-level"])

    def handle_endtag(self, tag):
        if tag == "h2":
            self.inside_heading = False

    def handle_data(self, data):
        if self.inside_heading:
            self.heading += data


def fetch_activity():
    request = Request(URL, headers={"User-Agent": "GitHubProfileActivity/1.0", "Accept": "text/html"})
    with urlopen(request, timeout=30) as response:
        page = response.read().decode("utf-8")

    parser = ContributionParser()
    parser.feed(page)
    days = sorted(parser.days.items())
    count = re.search(r"([0-9,]+)\s+contributions?", parser.heading)
    if not count or not 350 <= len(days) <= 380:
        raise ValueError("Unexpected GitHub calendar response; preserving existing GIF.")
    first, last = days[0][0], days[-1][0]
    if (last - first).days + 1 != len(days) or any(level not in range(5) for _, level in days):
        raise ValueError("Invalid calendar dates or contribution levels.")
    return int(count.group(1).replace(",", "")), days


def font(size, bold=False):
    family = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(family, size)
    except OSError:
        return ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", size)


def render(count, days):
    first, last = days[0][0], days[-1][0]
    start = first - timedelta(days=(first.weekday() + 1) % 7)
    weeks = (last - start).days // 7 + 1
    left, top, cell, gap = 26, 111, 14, 4
    muted, green = "#8ca0ac", "#81b9a0"
    frames = []
    for frame in range(24):
        phase = frame / 24 * 2 * math.pi
        image = Image.new("RGB", (WIDTH, HEIGHT), "#080d14")
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((0, 0, WIDTH - 1, HEIGHT - 1), radius=13, fill="#0e1720", outline="#20303b")
        draw.text((26, 23), "A C T I V I T Y", font=font(11, True), fill=green)
        draw.text((26, 46), f"{count:,} contributions", font=font(23, True), fill="#e5edf1")
        draw.text((WIDTH - 26, 65), "LAST 12 MONTHS · GITHUB", font=font(10), anchor="ra", fill=muted)
        last_month = None
        glow = Image.new("RGBA", image.size)
        glow_draw = ImageDraw.Draw(glow)
        for day, level in days:
            week, row = divmod((day - start).days, 7)
            x, y = left + week * (cell + gap), top + row * (cell + gap)
            bounds = (x, y, x + cell - 1, y + cell - 1)
            if day.month != last_month:
                if day.day < 8 and week < weeks - 1:
                    draw.text((x, top - 17), day.strftime("%b"), font=font(10), fill=muted)
                last_month = day.month
            color = PALETTE[level]
            if level >= 3:
                intensity = (1 + math.sin(phase + week * .8)) / 2
                red, base_green, blue = (int(color[i:i + 2], 16) for i in (1, 3, 5))
                brightness = .92 + .38 * intensity
                color = tuple(min(255, round(channel * brightness)) for channel in (red, base_green, blue))
                glow_draw.rounded_rectangle((x-2, y-2, x+cell+1, y+cell+1), radius=4,
                                            fill=(76, 245, 146, round(intensity * 110)))
            draw.rounded_rectangle(bounds, radius=3, fill=color)
        image = Image.alpha_composite(image.convert("RGBA"), glow.filter(ImageFilter.GaussianBlur(4))).convert("RGB")
        draw = ImageDraw.Draw(image)
        period = f"{first.strftime('%b %d, %Y')} – {last.strftime('%b %d, %Y')}"
        draw.text((26, 257), f"GitHub public activity · {period}", font=font(10), fill=muted)
        draw.text((842, 257), "Less", font=font(10), fill=muted)
        for level, color in enumerate(PALETTE):
            x = 873 + level * 15
            draw.rounded_rectangle((x, 257, x + 11, 268), radius=3, fill=color)
        draw.text((951, 257), "More", font=font(10), fill=muted)
        frames.append(image)
    OUTPUT.parent.mkdir(exist_ok=True)
    temporary = OUTPUT.with_suffix(".tmp")
    frames[0].save(temporary, format="GIF", save_all=True, append_images=frames[1:], duration=125, loop=0,
                   optimize=True, disposal=2)
    temporary.replace(OUTPUT)
    print(f"Rendered {len(days)} days and {count:,} contributions from {first} through {last}.")


if __name__ == "__main__":
    render(*fetch_activity())
