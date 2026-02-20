#!/usr/bin/env python3
"""
Test script for 30-second YouTube Short template.
Generates VERTICAL video (9:16, 1080x1920) for Shorts/TikTok/Reels.
Uses Seattle cost data with salary calculations.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

# Add scripts directory to path
sys.path.insert(0, str(Path(__file__).parent))

from video_generator import (
    NanoBananaImageGenerator,
    FFmpegIntegrator,
)
from PIL import Image, ImageDraw, ImageFont

# Load config
CONFIG_PATH = Path("~/.config/video-skills/config.json").expanduser()
with open(CONFIG_PATH) as f:
    config = json.load(f)

API_KEY = config["api_keys"]["google_cloud"]["api_key"]

# Video dimensions for vertical short (9:16)
VIDEO_WIDTH = 1080
VIDEO_HEIGHT = 1920

# Seattle cost data
SEATTLE_DATA = {
    "city": "Seattle",
    "state": "WA",
    "rent_1br": 2400,
    "utilities": 130 + 95 + 45 + 40,  # Internet + Electricity + Gas + Water = 310
    "food": 600,  # Estimated monthly grocery + some dining
    "transport": 99 + 100,  # Transit pass + misc = 199
    "healthcare": 550,  # Health insurance
    "extras": 55 + 75,  # Gym + Cell phone = 130
}


class VerticalTextOverlay:
    """Text overlay generator optimized for vertical (9:16) format."""

    def __init__(self):
        self.font_paths = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
        self._load_fonts()

    def _load_fonts(self):
        for font_path in self.font_paths:
            if Path(font_path).exists():
                # Larger fonts for vertical format (more screen space)
                self.font_title = ImageFont.truetype(font_path, 72)
                self.font_large = ImageFont.truetype(font_path, 64)
                self.font_medium = ImageFont.truetype(font_path, 48)
                self.font_small = ImageFont.truetype(font_path, 36)
                print(f"[TEXT] Loaded font: {font_path}")
                return
        # Fallback
        self.font_title = ImageFont.load_default()
        self.font_large = ImageFont.load_default()
        self.font_medium = ImageFont.load_default()
        self.font_small = ImageFont.load_default()

    def add_centered_overlay(
        self,
        image_path: str,
        title: str,
        subtitle: str = "",
        output_path: str = None,
        badge_color: str = None
    ) -> str:
        """Add centered text overlay optimized for vertical format."""
        img = Image.open(image_path).convert('RGBA')
        width, height = img.size

        overlay = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        # Semi-transparent background bar in center
        bar_height = 280 if subtitle else 160
        y_start = (height - bar_height) // 2
        draw.rectangle([0, y_start, width, y_start + bar_height], fill=(0, 0, 0, 200))

        # Badge color indicator on left edge
        if badge_color:
            colors = {"green": (0, 200, 0), "yellow": (255, 200, 0), "red": (255, 50, 50)}
            color = colors.get(badge_color, (255, 255, 255))
            draw.rectangle([0, y_start, 15, y_start + bar_height], fill=(*color, 255))

        # Title - centered
        bbox = draw.textbbox((0, 0), title, font=self.font_large)
        text_width = bbox[2] - bbox[0]
        x_title = (width - text_width) // 2
        draw.text((x_title, y_start + 40), title, font=self.font_large, fill=(255, 255, 255))

        # Subtitle - centered below title
        if subtitle:
            bbox = draw.textbbox((0, 0), subtitle, font=self.font_title)
            text_width = bbox[2] - bbox[0]
            x_sub = (width - text_width) // 2
            draw.text((x_sub, y_start + 130), subtitle, font=self.font_title, fill=(255, 220, 100))

        result = Image.alpha_composite(img, overlay)
        save_path = output_path or image_path
        result.convert('RGB').save(save_path)
        return save_path

    def add_hook_overlay(
        self,
        image_path: str,
        city: str,
        salary: float,
        output_path: str = None
    ) -> str:
        """Add hook scene overlay with city and salary question."""
        img = Image.open(image_path).convert('RGBA')
        width, height = img.size

        overlay = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        # Top gradient overlay
        for i in range(400):
            alpha = int(200 * (1 - i / 400))
            draw.rectangle([0, i, width, i + 1], fill=(0, 0, 0, alpha))

        # Bottom gradient overlay
        for i in range(400):
            alpha = int(200 * (i / 400))
            draw.rectangle([0, height - 400 + i, width, height - 400 + i + 1], fill=(0, 0, 0, alpha))

        # Title at top
        title = f"Cost of Living"
        bbox = draw.textbbox((0, 0), title, font=self.font_title)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, 80), title, font=self.font_title, fill=(255, 255, 255))

        # City name
        bbox = draw.textbbox((0, 0), city, font=self.font_title)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, 170), city, font=self.font_title, fill=(255, 220, 100))

        # Question at bottom
        question = f"Can you live here on"
        bbox = draw.textbbox((0, 0), question, font=self.font_medium)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, height - 250), question, font=self.font_medium, fill=(255, 255, 255))

        salary_text = f"${salary:,.0f}/year?"
        bbox = draw.textbbox((0, 0), salary_text, font=self.font_large)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, height - 180), salary_text, font=self.font_large, fill=(255, 220, 100))

        result = Image.alpha_composite(img, overlay)
        save_path = output_path or image_path
        result.convert('RGB').save(save_path)
        return save_path

    def add_taxes_overlay(
        self,
        image_path: str,
        taxes: dict,
        output_path: str = None
    ) -> str:
        """Add tax breakdown overlay."""
        img = Image.open(image_path).convert('RGBA')
        width, height = img.size

        overlay = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        # Background box
        box_height = 400
        y_start = (height - box_height) // 2
        draw.rectangle([40, y_start, width - 40, y_start + box_height], fill=(0, 0, 0, 220))

        # Title
        title = "Taxes"
        bbox = draw.textbbox((0, 0), title, font=self.font_large)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, y_start + 30), title, font=self.font_large, fill=(255, 255, 255))

        # Tax items
        y = y_start + 120
        items = [
            (f"Federal:", f"-${taxes['federal']:,.0f}"),
            (f"Social Security:", f"-${taxes['social_security']:,.0f}"),
            (f"Medicare:", f"-${taxes['medicare']:,.0f}"),
        ]

        for label, value in items:
            draw.text((80, y), label, font=self.font_medium, fill=(200, 200, 200))
            bbox = draw.textbbox((0, 0), value, font=self.font_medium)
            text_width = bbox[2] - bbox[0]
            draw.text((width - 80 - text_width, y), value, font=self.font_medium, fill=(255, 100, 100))
            y += 70

        result = Image.alpha_composite(img, overlay)
        save_path = output_path or image_path
        result.convert('RGB').save(save_path)
        return save_path

    def add_badge_overlay(
        self,
        image_path: str,
        badge_emoji: str,
        badge_text: str,
        savings_pct: int,
        output_path: str = None
    ) -> str:
        """Add financial health badge overlay."""
        img = Image.open(image_path).convert('RGBA')
        width, height = img.size

        overlay = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        # Full screen semi-transparent
        draw.rectangle([0, 0, width, height], fill=(0, 0, 0, 180))

        # Badge color
        if "Comfortable" in badge_text:
            color = (0, 200, 0)
        elif "Tight" in badge_text:
            color = (255, 200, 0)
        else:
            color = (255, 50, 50)

        # Large colored circle
        center_x, center_y = width // 2, height // 2 - 100
        radius = 150
        draw.ellipse([center_x - radius, center_y - radius,
                      center_x + radius, center_y + radius], fill=(*color, 255))

        # Percentage in circle
        pct_text = f"{savings_pct}%"
        bbox = draw.textbbox((0, 0), pct_text, font=self.font_title)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        draw.text(((width - text_width) // 2, center_y - text_height // 2),
                  pct_text, font=self.font_title, fill=(255, 255, 255))

        # Label
        label = "Savings Rate"
        bbox = draw.textbbox((0, 0), label, font=self.font_medium)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, center_y + radius + 40),
                  label, font=self.font_medium, fill=(200, 200, 200))

        # Badge text
        badge_full = f"{badge_emoji} {badge_text}"
        bbox = draw.textbbox((0, 0), badge_full, font=self.font_large)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, center_y + radius + 120),
                  badge_full, font=self.font_large, fill=(*color, 255))

        result = Image.alpha_composite(img, overlay)
        save_path = output_path or image_path
        result.convert('RGB').save(save_path)
        return save_path


def calculate_taxes(annual_salary: float, state: str = "WA") -> dict:
    """Calculate federal and state taxes for given salary."""
    monthly_gross = annual_salary / 12

    # Federal tax (simplified 2024 brackets - single filer)
    if annual_salary <= 11600:
        federal_annual = annual_salary * 0.10
    elif annual_salary <= 47150:
        federal_annual = 1160 + (annual_salary - 11600) * 0.12
    elif annual_salary <= 100525:
        federal_annual = 5426 + (annual_salary - 47150) * 0.22
    elif annual_salary <= 191950:
        federal_annual = 17168.50 + (annual_salary - 100525) * 0.24
    else:
        federal_annual = 39110.50 + (annual_salary - 191950) * 0.32

    federal_monthly = federal_annual / 12

    # State tax (WA has no state income tax)
    state_tax = 0 if state == "WA" else (annual_salary * 0.05) / 12

    # Social Security (6.2% up to $168,600)
    ss_annual = min(annual_salary, 168600) * 0.062
    ss_monthly = ss_annual / 12

    # Medicare (1.45%)
    medicare_annual = annual_salary * 0.0145
    medicare_monthly = medicare_annual / 12

    total_tax = federal_monthly + state_tax + ss_monthly + medicare_monthly
    net = monthly_gross - total_tax

    return {
        "annual_salary": annual_salary,
        "monthly_gross": round(monthly_gross, 0),
        "federal": round(federal_monthly, 0),
        "state": round(state_tax, 0),
        "social_security": round(ss_monthly, 0),
        "medicare": round(medicare_monthly, 0),
        "total_tax": round(total_tax, 0),
        "monthly_net": round(net, 0),
    }


def calculate_budget(taxes: dict, costs: dict) -> dict:
    """Calculate budget breakdown and financial health."""
    net = taxes["monthly_net"]

    rent = costs["rent_1br"]
    food = costs["food"]
    transport = costs["transport"]
    other = costs["utilities"] + costs["healthcare"] + costs["extras"]

    total_expenses = rent + food + transport + other
    savings = net - total_expenses

    # Calculate percentages
    rent_pct = round(rent / net * 100)
    food_pct = round(food / net * 100)
    transport_pct = round(transport / net * 100)
    other_pct = round(other / net * 100)
    total_pct = round(total_expenses / net * 100)
    savings_pct = round(savings / net * 100)

    # Financial health badge
    if savings_pct >= 25:
        badge = ("🟢", "Comfortable")
    elif savings_pct >= 10:
        badge = ("🟡", "Tight")
    else:
        badge = ("🔴", "Risky")

    return {
        "rent": rent,
        "rent_pct": rent_pct,
        "food": food,
        "food_pct": food_pct,
        "transport": transport,
        "transport_pct": transport_pct,
        "other": other,
        "other_pct": other_pct,
        "total_expenses": total_expenses,
        "total_pct": total_pct,
        "savings": savings,
        "savings_pct": savings_pct,
        "badge_emoji": badge[0],
        "badge_text": badge[1],
    }


def generate_30s_short_vertical(city: str, annual_salary: float, output_dir: str):
    """Generate a 30-second vertical YouTube Short (9:16, 1080x1920)."""

    output_path = Path(output_dir).expanduser()
    output_path.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print(f"GENERATING VERTICAL 30s SHORT (9:16, 1080x1920)")
    print(f"City: {city} | Salary: ${annual_salary:,.0f}/year")
    print("=" * 60)

    # Calculate finances
    taxes = calculate_taxes(annual_salary, SEATTLE_DATA["state"])
    budget = calculate_budget(taxes, SEATTLE_DATA)

    print(f"\n📊 Financial Summary:")
    print(f"   Gross: ${taxes['monthly_gross']:,.0f}/mo")
    print(f"   Net:   ${taxes['monthly_net']:,.0f}/mo")
    print(f"   Expenses: ${budget['total_expenses']:,.0f}/mo ({budget['total_pct']}%)")
    print(f"   Savings: ${budget['savings']:,.0f}/mo ({budget['savings_pct']}%)")
    print(f"   Badge: {budget['badge_emoji']} {budget['badge_text']}")

    # Initialize generators
    img_gen = NanoBananaImageGenerator(api_key=API_KEY)
    text_gen = VerticalTextOverlay()
    ffmpeg = FFmpegIntegrator()

    # Define scenes with timing from template (vertical-optimized prompts)
    scenes = [
        {
            "id": "hook",
            "duration": 2,
            "prompt": f"Dramatic vertical aerial view of {city} skyline at sunset, tall skyscrapers reaching up, mobile wallpaper style, cinematic",
            "overlay_type": "hook",
        },
        {
            "id": "income",
            "duration": 2,
            "prompt": f"Modern office desk vertical composition, paycheck document centered, laptop and coffee, professional setting",
            "title": "Monthly Salary",
            "subtitle": f"${taxes['monthly_gross']:,.0f}",
        },
        {
            "id": "taxes",
            "duration": 3,
            "prompt": "Tax documents and calculator vertical arrangement, IRS forms stacked, organized desk view from above",
            "overlay_type": "taxes",
        },
        {
            "id": "takehome",
            "duration": 2,
            "prompt": "Smartphone screen showing bank app with balance, mobile banking interface, vertical phone display",
            "title": "Take-Home Pay",
            "subtitle": f"${taxes['monthly_net']:,.0f}",
        },
        {
            "id": "housing",
            "duration": 4,
            "prompt": f"Tall modern apartment building in {city} looking up from street level, vertical perspective, for rent sign visible",
            "title": "Rent (1BR)",
            "subtitle": f"${budget['rent']:,} ({budget['rent_pct']}%)",
        },
        {
            "id": "food",
            "duration": 3,
            "prompt": f"Supermarket aisle vertical view, grocery shelves stacked high, shopping cart perspective looking up",
            "title": "Food",
            "subtitle": f"${budget['food']:,} ({budget['food_pct']}%)",
        },
        {
            "id": "transport",
            "duration": 3,
            "prompt": f"City bus or train in {city}, vertical composition, urban transit station, commuters",
            "title": "Transport",
            "subtitle": f"${budget['transport']:,} ({budget['transport_pct']}%)",
        },
        {
            "id": "other",
            "duration": 3,
            "prompt": "Utility bills and receipts stacked vertically, electric bill, phone bill, gym card, organized expense documents",
            "title": "Utilities + Extras",
            "subtitle": f"${budget['other']:,} ({budget['other_pct']}%)",
        },
        {
            "id": "total",
            "duration": 3,
            "prompt": "Budget app on phone screen, expense pie chart, vertical mobile interface, financial tracking dashboard",
            "title": "Total Expenses",
            "subtitle": f"${budget['total_expenses']:,} ({budget['total_pct']}%)",
        },
        {
            "id": "savings",
            "duration": 3,
            "prompt": "Piggy bank with coins stacked vertically, savings jar, money growing upward, financial growth concept",
            "title": "Savings",
            "subtitle": f"${budget['savings']:,} ({budget['savings_pct']}%)",
        },
        {
            "id": "badge",
            "duration": 2,
            "prompt": f"Abstract gradient background with {city} skyline silhouette at bottom, clean vertical design, infographic style",
            "overlay_type": "badge",
        },
    ]

    # Generate each scene
    scene_images = []

    for i, scene in enumerate(scenes):
        print(f"\n[{i+1}/{len(scenes)}] Generating: {scene['id']} ({scene['duration']}s)")

        # Generate reference image (9:16 vertical)
        img_path = output_path / f"scene_{i:02d}_{scene['id']}.png"

        print(f"   📸 Generating vertical image (1080x1920)...")
        generated_img = img_gen.generate_image(
            prompt=scene["prompt"],
            output_path=str(img_path),
            aspect_ratio="9:16",
            width=VIDEO_WIDTH,
            height=VIDEO_HEIGHT
        )

        if generated_img:
            # Add text overlay based on type
            print(f"   ✏️  Adding text overlay...")

            overlay_type = scene.get("overlay_type", "standard")

            if overlay_type == "hook":
                text_gen.add_hook_overlay(
                    image_path=generated_img,
                    city=city,
                    salary=annual_salary,
                    output_path=generated_img
                )
            elif overlay_type == "taxes":
                text_gen.add_taxes_overlay(
                    image_path=generated_img,
                    taxes=taxes,
                    output_path=generated_img
                )
            elif overlay_type == "badge":
                text_gen.add_badge_overlay(
                    image_path=generated_img,
                    badge_emoji=budget["badge_emoji"],
                    badge_text=budget["badge_text"],
                    savings_pct=budget["savings_pct"],
                    output_path=generated_img
                )
            else:
                text_gen.add_centered_overlay(
                    image_path=generated_img,
                    title=scene.get("title", ""),
                    subtitle=scene.get("subtitle", ""),
                    output_path=generated_img
                )

            scene_images.append({
                "path": generated_img,
                "duration": scene["duration"]
            })
            print(f"   ✅ Done: {img_path.name}")
        else:
            print(f"   ❌ Failed to generate image")

    # Create video slideshow from images
    print(f"\n🎬 Creating vertical video slideshow...")

    # Create individual scene videos with correct duration
    scene_videos = []
    for i, scene_img in enumerate(scene_images):
        scene_video = output_path / f"video_{i:02d}.mp4"

        cmd = [
            "ffmpeg", "-y",
            "-loop", "1",
            "-i", scene_img["path"],
            "-c:v", "libx264",
            "-profile:v", "high",
            "-level", "4.0",
            "-pix_fmt", "yuv420p",
            "-t", str(scene_img["duration"]),
            "-r", "30",  # 30fps for smooth playback on social media
            "-s", f"{VIDEO_WIDTH}x{VIDEO_HEIGHT}",
            "-movflags", "+faststart",
            str(scene_video)
        ]

        subprocess.run(cmd, capture_output=True, check=True)
        scene_videos.append(str(scene_video))
        print(f"   Created: video_{i:02d}.mp4 ({scene_img['duration']}s)")

    # Concatenate all scene videos with fade transitions
    final_mp4 = output_path / f"{city.lower().replace(' ', '_')}_30s_vertical.mp4"
    final_mov = output_path / f"{city.lower().replace(' ', '_')}_30s_vertical.mov"

    print(f"\n🔗 Concatenating {len(scene_videos)} scenes...")
    ffmpeg.concatenate_videos(
        video_paths=scene_videos,
        output_path=str(final_mp4),
        transition="fade",
        transition_duration=0.3
    )

    # Also create ProRes MOV
    print(f"📦 Creating ProRes MOV...")
    cmd = [
        "ffmpeg", "-y",
        "-i", str(final_mp4),
        "-c:v", "prores_ks",
        "-profile:v", "3",
        "-pix_fmt", "yuv422p10le",
        str(final_mov)
    ]
    subprocess.run(cmd, capture_output=True, check=True)

    # Get final info
    duration = ffmpeg.get_video_duration(str(final_mp4))
    mp4_size = final_mp4.stat().st_size / (1024 * 1024)
    mov_size = final_mov.stat().st_size / (1024 * 1024)

    # Get video dimensions
    probe_cmd = ["ffprobe", "-v", "quiet", "-select_streams", "v:0",
                 "-show_entries", "stream=width,height", "-of", "csv=p=0", str(final_mp4)]
    result = subprocess.run(probe_cmd, capture_output=True, text=True)
    dimensions = result.stdout.strip()

    print(f"\n{'=' * 60}")
    print("✅ COMPLETE!")
    print(f"{'=' * 60}")
    print(f"\n📁 {final_mp4.name}")
    print(f"   Resolution: {dimensions}")
    print(f"   Duration: {duration:.1f}s | Size: {mp4_size:.1f} MB")
    print(f"\n📁 {final_mov.name}")
    print(f"   Duration: {duration:.1f}s | Size: {mov_size:.1f} MB")
    print(f"\n📂 Output: {output_path}")

    return str(final_mp4)


if __name__ == "__main__":
    # Test with Seattle at $80,000 salary
    city = "Seattle"
    salary = 80000
    output_dir = "~/Videos/cost-of-living/seattle/30s-vertical"

    generate_30s_short_vertical(city, salary, output_dir)
