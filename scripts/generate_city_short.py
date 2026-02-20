#!/usr/bin/env python3
"""
Universal Cost of Living Short Video Generator

Usage:
    python generate_city_short.py <city_data.json> [output_dir]

Example:
    python generate_city_short.py ../templates/houston_2026.json ~/Videos/houston
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

# Add scripts directory to path
sys.path.insert(0, str(Path(__file__).parent))

from video_generator import NanoBananaImageGenerator, FFmpegIntegrator

try:
    from PIL import Image, ImageDraw, ImageFont
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    print("[ERROR] Pillow not installed. Run: pip install Pillow")
    sys.exit(1)

# Video dimensions for vertical short (9:16)
VIDEO_WIDTH = 1080
VIDEO_HEIGHT = 1920

# Load API config
CONFIG_PATH = Path("~/.config/video-skills/config.json").expanduser()

# Audio assets
AUDIO_DIR = Path(__file__).parent.parent / "assets" / "audio"
BACKGROUND_MUSIC = AUDIO_DIR / "cost_of_living_30s.mp3"


def add_audio_to_video(video_path: str, audio_path: str, output_path: str, volume: float = 0.3) -> str:
    """Add audio track to video with specified volume."""
    cmd = [
        "ffmpeg", "-y",
        "-i", video_path,
        "-i", audio_path,
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "128k",
        "-filter:a", f"volume={volume}",
        "-map", "0:v:0", "-map", "1:a:0",
        "-shortest",
        output_path
    ]
    result = subprocess.run(cmd, capture_output=True)
    if result.returncode == 0:
        return output_path
    else:
        print(f"[WARNING] Failed to add audio: {result.stderr.decode()}")
        return video_path


def substitute_prompt_variables(prompt: str, data: dict) -> str:
    """Substitute {variable} placeholders in prompts with actual data values."""
    # Build substitution dict from data
    subs = {
        "city": data.get("city", ""),
        "state": data.get("state", ""),
        "state_full": data.get("state_full", data.get("state", "")),
    }

    # Add local details if present
    local = data.get("local", {})
    subs.update({
        "landmarks": local.get("landmarks", "skyline"),
        "nickname": local.get("nickname", ""),
        "grocery_store": local.get("grocery_store", "local"),
        "highway": local.get("highway", "highway"),
        "climate": local.get("climate", "local climate"),
        "vibe": local.get("vibe", "city vibe"),
    })

    # Perform substitution
    result = prompt
    for key, value in subs.items():
        result = result.replace(f"{{{key}}}", value)

    return result


class UniversalTextOverlay:
    """Universal text overlay generator for any city data."""

    def __init__(self):
        self.font_paths = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
        ]
        self._load_fonts()

    def _load_fonts(self):
        for font_path in self.font_paths:
            if Path(font_path).exists():
                self.font_title = ImageFont.truetype(font_path, 64)
                self.font_large = ImageFont.truetype(font_path, 56)
                self.font_medium = ImageFont.truetype(font_path, 42)
                self.font_small = ImageFont.truetype(font_path, 32)
                self.font_tiny = ImageFont.truetype(font_path, 26)
                self.font_micro = ImageFont.truetype(font_path, 22)
                return
        # Fallback
        default = ImageFont.load_default()
        self.font_title = self.font_large = self.font_medium = default
        self.font_small = self.font_tiny = self.font_micro = default

    def _center_text(self, draw, text, font, y, width, fill):
        """Helper to draw centered text."""
        bbox = draw.textbbox((0, 0), text, font=font)
        x = (width - (bbox[2] - bbox[0])) // 2
        draw.text((x, y), text, font=font, fill=fill)

    def add_hook(self, image_path, data, output_path=None):
        """Hook scene: City name, year, salary question - CENTERED."""
        img = Image.open(image_path).convert('RGBA')
        width, height = img.size
        overlay = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        # Semi-transparent center box
        box_h = 400
        y = (height - box_h) // 2
        draw.rectangle([40, y, width - 40, y + box_h], fill=(0, 0, 0, 200))

        # All text centered vertically
        self._center_text(draw, f"{data['city']} Cost of Living", self.font_title, y + 40, width, (255, 255, 255))
        self._center_text(draw, f"({data['year']})", self.font_large, y + 120, width, (255, 220, 100))
        self._center_text(draw, "Can you live here on", self.font_medium, y + 220, width, (255, 255, 255))
        self._center_text(draw, f"${data['income']['annual_salary']:,}/year?", self.font_title, y + 290, width, (255, 220, 100))

        result = Image.alpha_composite(img, overlay)
        save_path = output_path or image_path
        result.convert('RGB').save(save_path)
        return save_path

    def add_income_with_source(self, image_path, data, output_path=None):
        """Income scene with source citation."""
        img = Image.open(image_path).convert('RGBA')
        width, height = img.size
        overlay = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        y = (height - 420) // 2
        draw.rectangle([40, y, width - 40, y + 420], fill=(0, 0, 0, 220))

        self._center_text(draw, "Monthly Salary", self.font_large, y + 25, width, (255, 255, 255))
        self._center_text(draw, "(before tax)", self.font_medium, y + 90, width, (180, 180, 180))
        self._center_text(draw, f"${data['income']['monthly_gross']:,}", self.font_title, y + 155, width, (255, 220, 100))

        # Source box
        draw.rectangle([60, y + 240, width - 60, y + 400], fill=(30, 30, 60, 200))
        src = data['income']['source']
        self._center_text(draw, "Based on Household Income", self.font_small, y + 255, width, (150, 200, 255))
        self._center_text(draw, f"{data['city']} Median: {src['median_range']}", self.font_tiny, y + 300, width, (200, 200, 200))
        self._center_text(draw, f"Source: {src['agency']}, {src['dataset']}", self.font_tiny, y + 340, width, (150, 150, 150))
        self._center_text(draw, f"({src['release_note']})", self.font_micro, y + 375, width, (120, 120, 120))

        result = Image.alpha_composite(img, overlay)
        save_path = output_path or image_path
        result.convert('RGB').save(save_path)
        return save_path

    def add_taxes(self, image_path, data, output_path=None):
        """Taxes scene with detailed breakdown."""
        img = Image.open(image_path).convert('RGBA')
        width, height = img.size
        overlay = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        taxes = data['taxes']
        y = (height - 520) // 2
        draw.rectangle([40, y, width - 40, y + 520], fill=(0, 0, 0, 220))

        self._center_text(draw, "Taxes", self.font_large, y + 20, width, (255, 255, 255))

        items = [
            ("Federal", taxes["federal"], (255, 100, 100)),
            ("Social Security", taxes["social_security"], (255, 100, 100)),
            ("Medicare", taxes["medicare"], (255, 100, 100)),
            ("State Tax", taxes["state"], (100, 255, 100) if taxes["state"] == 0 else (255, 100, 100)),
            ("City Tax", taxes["city"], (100, 255, 100) if taxes["city"] == 0 else (255, 100, 100)),
        ]

        line_y = y + 100
        for label, amount, color in items:
            draw.text((80, line_y), label, font=self.font_medium, fill=(200, 200, 200))
            amt_text = f"-${amount:,}" if amount > 0 else "$0"
            bbox = draw.textbbox((0, 0), amt_text, font=self.font_medium)
            draw.text((width - 80 - (bbox[2] - bbox[0]), line_y), amt_text, font=self.font_medium, fill=color)
            line_y += 55

        # Total
        line_y += 20
        draw.rectangle([60, line_y - 5, width - 60, line_y + 50], fill=(50, 50, 50, 200))
        draw.text((80, line_y + 5), "Total Taxes", font=self.font_medium, fill=(255, 255, 255))
        total_text = f"-${taxes['total']:,}"
        bbox = draw.textbbox((0, 0), total_text, font=self.font_medium)
        draw.text((width - 80 - (bbox[2] - bbox[0]), line_y + 5), total_text, font=self.font_medium, fill=(255, 100, 100))

        result = Image.alpha_composite(img, overlay)
        save_path = output_path or image_path
        result.convert('RGB').save(save_path)
        return save_path

    def add_takehome(self, image_path, data, output_path=None):
        """Take-home pay scene."""
        img = Image.open(image_path).convert('RGBA')
        width, height = img.size
        overlay = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        y = (height - 250) // 2
        draw.rectangle([40, y, width - 40, y + 250], fill=(0, 0, 0, 220))

        self._center_text(draw, "Monthly Take-Home", self.font_large, y + 40, width, (255, 255, 255))
        self._center_text(draw, f"${data['monthly_net']:,}", self.font_title, y + 130, width, (100, 255, 100))

        result = Image.alpha_composite(img, overlay)
        save_path = output_path or image_path
        result.convert('RGB').save(save_path)
        return save_path

    def add_expense_category(self, image_path, data, category_key, title, output_path=None):
        """Generic expense category with item breakdown."""
        img = Image.open(image_path).convert('RGBA')
        width, height = img.size
        overlay = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        cat = data['expenses'][category_key]
        items = cat['items']

        box_h = 180 + (len(items) * 50) + 100
        y = (height - box_h) // 2
        draw.rectangle([40, y, width - 40, y + box_h], fill=(0, 0, 0, 220))

        self._center_text(draw, title, self.font_large, y + 25, width, (255, 255, 255))

        line_y = y + 100
        for item in items:
            draw.text((80, line_y), item['name'], font=self.font_small, fill=(200, 200, 200))
            amt_text = f"${item['amount']:,}"
            bbox = draw.textbbox((0, 0), amt_text, font=self.font_small)
            draw.text((width - 80 - (bbox[2] - bbox[0]), line_y), amt_text, font=self.font_small, fill=(200, 200, 200))
            line_y += 50

        # Total
        line_y += 15
        draw.rectangle([60, line_y - 5, width - 60, line_y + 55], fill=(50, 50, 50, 200))
        draw.text((80, line_y + 5), "Total", font=self.font_medium, fill=(255, 255, 255))
        pct = round(cat['total'] / data['monthly_net'] * 100)
        total_text = f"${cat['total']:,} ({pct}%)"
        bbox = draw.textbbox((0, 0), total_text, font=self.font_medium)
        draw.text((width - 80 - (bbox[2] - bbox[0]), line_y + 5), total_text, font=self.font_medium, fill=(255, 220, 100))

        # Range
        line_y += 70
        self._center_text(draw, f"Range: {cat['range']}", self.font_tiny, line_y, width, (150, 150, 150))

        result = Image.alpha_composite(img, overlay)
        save_path = output_path or image_path
        result.convert('RGB').save(save_path)
        return save_path

    def add_total_expenses(self, image_path, data, output_path=None):
        """Total expenses scene."""
        img = Image.open(image_path).convert('RGBA')
        width, height = img.size
        overlay = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        summary = data['summary']
        pct = round(summary['total_expenses'] / data['monthly_net'] * 100)

        y = (height - 300) // 2
        draw.rectangle([40, y, width - 40, y + 300], fill=(0, 0, 0, 220))

        self._center_text(draw, "Total Expenses", self.font_large, y + 30, width, (255, 255, 255))
        self._center_text(draw, f"${summary['total_expenses']:,}", self.font_title, y + 110, width, (255, 150, 100))
        self._center_text(draw, f"({pct}% of take-home)", self.font_medium, y + 200, width, (200, 200, 200))

        result = Image.alpha_composite(img, overlay)
        save_path = output_path or image_path
        result.convert('RGB').save(save_path)
        return save_path

    def add_savings(self, image_path, data, output_path=None):
        """Savings scene."""
        img = Image.open(image_path).convert('RGBA')
        width, height = img.size
        overlay = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        summary = data['summary']

        y = (height - 300) // 2
        draw.rectangle([40, y, width - 40, y + 300], fill=(0, 0, 0, 220))

        self._center_text(draw, "Savings", self.font_large, y + 30, width, (255, 255, 255))

        color = (100, 255, 150) if summary['savings'] >= 0 else (255, 100, 100)
        self._center_text(draw, f"${summary['savings']:,}", self.font_title, y + 110, width, color)
        self._center_text(draw, f"({summary['savings_pct']}% of take-home)", self.font_medium, y + 200, width, (200, 200, 200))

        result = Image.alpha_composite(img, overlay)
        save_path = output_path or image_path
        result.convert('RGB').save(save_path)
        return save_path

    def add_badge(self, image_path, data, output_path=None):
        """Financial health badge scene."""
        img = Image.open(image_path).convert('RGBA')
        width, height = img.size
        overlay = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        draw.rectangle([0, 0, width, height], fill=(0, 0, 0, 180))

        badge = data['summary']['badge']
        pct = data['summary']['savings_pct']

        if "Comfortable" in badge['text']:
            color = (0, 200, 0)
        elif "Tight" in badge['text']:
            color = (255, 200, 0)
        else:
            color = (255, 50, 50)

        cx, cy = width // 2, height // 2 - 100
        r = 160
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(*color, 255))

        self._center_text(draw, f"{pct}%", self.font_title, cy - 30, width, (255, 255, 255))
        self._center_text(draw, "Savings Rate", self.font_medium, cy + r + 40, width, (200, 200, 200))
        self._center_text(draw, f"{badge['emoji']} {badge['text']}", self.font_large, cy + r + 120, width, (*color, 255))
        self._center_text(draw, "Financial Health", self.font_large, 100, width, (255, 255, 255))

        result = Image.alpha_composite(img, overlay)
        save_path = output_path or image_path
        result.convert('RGB').save(save_path)
        return save_path

    def add_source_disclosure(self, image_path, data, output_path=None):
        """Source disclosure and disclaimer scene - CENTERED."""
        img = Image.open(image_path).convert('RGBA')
        width, height = img.size
        overlay = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        draw.rectangle([0, 0, width, height], fill=(0, 0, 0, 220))

        src = data['income']['source']
        disc = data['disclaimer']

        # Calculate total content height: title(70) + gap(30) + income_box(220) + gap(30) + cost_box(140) + gap(30) + disclaimer_box(120) = 640
        content_h = 640
        start_y = (height - content_h) // 2

        self._center_text(draw, "Data Sources", self.font_large, start_y, width, (255, 255, 255))

        y = start_y + 100  # After title + gap

        # Income Source Box
        draw.rectangle([50, y, width - 50, y + 220], fill=(30, 40, 60, 200))
        self._center_text(draw, "Income Benchmark", self.font_medium, y + 15, width, (150, 200, 255))
        self._center_text(draw, src['income_type'], self.font_small, y + 70, width, (255, 220, 100))
        self._center_text(draw, f"{data['city']}: {src['median_range']}", self.font_small, y + 115, width, (200, 200, 200))
        self._center_text(draw, f"Source: {src['agency']}", self.font_tiny, y + 160, width, (150, 150, 150))
        self._center_text(draw, f"{src['dataset']} ({src['release_note']})", self.font_micro, y + 195, width, (120, 120, 120))

        y += 250  # Income box + gap

        # Cost Estimates Box
        draw.rectangle([50, y, width - 50, y + 140], fill=(40, 50, 40, 200))
        self._center_text(draw, "Cost Estimates", self.font_medium, y + 15, width, (150, 255, 150))
        self._center_text(draw, f"{data['year']} projection with {disc['inflation_note']}", self.font_tiny, y + 70, width, (200, 200, 200))
        self._center_text(draw, f"Based on {data['city']} averages", self.font_tiny, y + 105, width, (150, 150, 150))

        y += 170  # Cost box + gap

        # Disclaimer Box
        draw.rectangle([50, y, width - 50, y + 120], fill=(50, 40, 40, 200))
        self._center_text(draw, "Disclaimer", self.font_small, y + 15, width, (255, 180, 150))
        self._center_text(draw, disc['assumptions'], self.font_tiny, y + 60, width, (180, 180, 180))
        self._center_text(draw, disc['variation_note'], self.font_micro, y + 95, width, (140, 140, 140))

        result = Image.alpha_composite(img, overlay)
        save_path = output_path or image_path
        result.convert('RGB').save(save_path)
        return save_path

    def add_comfort_salary(self, image_path, data, output_path=None):
        """Comfort salary scene: salary needed for 25% savings + jobs list - CENTERED."""
        img = Image.open(image_path).convert('RGBA')
        width, height = img.size
        overlay = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        draw.rectangle([0, 0, width, height], fill=(0, 0, 0, 200))

        comfort = data.get('comfort_salary', {})
        salary = comfort.get('annual_salary', 0)
        jobs = comfort.get('jobs', [])

        # Calculate content height
        jobs_height = len(jobs) * 45
        content_h = 500 + jobs_height
        start_y = (height - content_h) // 2

        # Title
        self._center_text(draw, "Want to Live Comfortably?", self.font_large, start_y, width, (255, 255, 255))
        self._center_text(draw, "(25%+ savings)", self.font_medium, start_y + 70, width, (100, 255, 150))

        # Salary needed box
        y = start_y + 150
        draw.rectangle([50, y, width - 50, y + 130], fill=(0, 100, 50, 200))
        self._center_text(draw, "Salary Needed", self.font_medium, y + 15, width, (200, 255, 200))
        self._center_text(draw, f"${salary:,}/year", self.font_title, y + 65, width, (100, 255, 100))

        # Jobs section
        y += 160
        self._center_text(draw, f"Jobs in {data['city']} that pay this:", self.font_small, y, width, (200, 200, 200))

        y += 50
        for job in jobs[:6]:  # Max 6 jobs
            job_name = job.get('title', '')
            job_salary = job.get('salary', '')
            draw.rectangle([60, y, width - 60, y + 40], fill=(40, 40, 60, 180))
            draw.text((80, y + 5), f"• {job_name}", font=self.font_small, fill=(255, 255, 255))
            salary_text = job_salary
            bbox = draw.textbbox((0, 0), salary_text, font=self.font_small)
            draw.text((width - 80 - (bbox[2] - bbox[0]), y + 5), salary_text, font=self.font_small, fill=(100, 255, 150))
            y += 45

        result = Image.alpha_composite(img, overlay)
        save_path = output_path or image_path
        result.convert('RGB').save(save_path)
        return save_path


def generate_city_short(data_file: str, output_dir: str = None):
    """Generate a cost of living short video from city data JSON."""

    # Load city data
    data_path = Path(data_file)
    if not data_path.exists():
        print(f"[ERROR] Data file not found: {data_file}")
        sys.exit(1)

    with open(data_path) as f:
        data = json.load(f)

    city = data['city']
    year = data['year']

    # Setup output directory
    if output_dir:
        output_path = Path(output_dir).expanduser()
    else:
        output_path = Path(f"~/Videos/cost-of-living/{city.lower().replace(' ', '_')}/30s-short").expanduser()
    output_path.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print(f"GENERATING: {city} Cost of Living ({year})")
    print(f"Format: 9:16 Vertical (1080x1920)")
    print("=" * 60)

    # Load API config
    with open(CONFIG_PATH) as f:
        config = json.load(f)
    api_key = config["api_keys"]["google_cloud"]["api_key"]

    # Initialize generators
    img_gen = NanoBananaImageGenerator(api_key=api_key)
    text_gen = UniversalTextOverlay()
    ffmpeg = FFmpegIntegrator()

    # Define scenes - substitute variables in prompts
    raw_prompts = data['video_prompts']
    prompts = {k: substitute_prompt_variables(v, data) for k, v in raw_prompts.items() if not k.startswith('_')}

    print(f"\nPrompt variables substituted:")
    print(f"  city: {data['city']}")
    print(f"  state_full: {data.get('state_full', data['state'])}")
    if 'local' in data:
        print(f"  grocery_store: {data['local'].get('grocery_store', 'N/A')}")
        print(f"  landmarks: {data['local'].get('landmarks', 'N/A')}")

    scenes = [
        {"id": "hook", "duration": 2, "prompt": prompts['hook'], "overlay": "hook"},
        {"id": "income", "duration": 3, "prompt": prompts['income'], "overlay": "income"},
        {"id": "taxes", "duration": 3, "prompt": prompts['taxes'], "overlay": "taxes"},
        {"id": "takehome", "duration": 2, "prompt": prompts['takehome'], "overlay": "takehome"},
        {"id": "housing", "duration": 3, "prompt": prompts['housing'], "overlay": "expense", "category": "housing", "title": "Housing"},
        {"id": "utilities", "duration": 3, "prompt": prompts['utilities'], "overlay": "expense", "category": "utilities", "title": "Utilities"},
        {"id": "food", "duration": 3, "prompt": prompts['food'], "overlay": "expense", "category": "food", "title": "Food"},
        {"id": "transport", "duration": 3, "prompt": prompts['transport'], "overlay": "expense", "category": "transportation", "title": "Transportation"},
        {"id": "lifestyle", "duration": 2, "prompt": prompts['lifestyle'], "overlay": "expense", "category": "lifestyle", "title": "Phone + Lifestyle"},
        {"id": "total", "duration": 2, "prompt": prompts['total'], "overlay": "total"},
        {"id": "savings", "duration": 2, "prompt": prompts['savings'], "overlay": "savings"},
        {"id": "badge", "duration": 2, "prompt": prompts['badge'], "overlay": "badge"},
        {"id": "comfort", "duration": 4, "prompt": prompts.get('comfort', prompts['badge']), "overlay": "comfort"},
        {"id": "source", "duration": 4, "prompt": prompts['source'], "overlay": "source"},
    ]

    # Generate scenes
    scene_images = []
    for i, scene in enumerate(scenes):
        print(f"\n[{i+1}/{len(scenes)}] {scene['id']} ({scene['duration']}s)")
        img_path = output_path / f"scene_{i:02d}_{scene['id']}.png"

        print(f"   Generating image...")
        generated_img = img_gen.generate_image(
            prompt=scene["prompt"],
            output_path=str(img_path),
            aspect_ratio="9:16",
            width=VIDEO_WIDTH,
            height=VIDEO_HEIGHT
        )

        if generated_img:
            print(f"   Adding overlay...")
            overlay_type = scene['overlay']

            if overlay_type == "hook":
                text_gen.add_hook(generated_img, data, generated_img)
            elif overlay_type == "income":
                text_gen.add_income_with_source(generated_img, data, generated_img)
            elif overlay_type == "taxes":
                text_gen.add_taxes(generated_img, data, generated_img)
            elif overlay_type == "takehome":
                text_gen.add_takehome(generated_img, data, generated_img)
            elif overlay_type == "expense":
                text_gen.add_expense_category(generated_img, data, scene['category'], scene['title'], generated_img)
            elif overlay_type == "total":
                text_gen.add_total_expenses(generated_img, data, generated_img)
            elif overlay_type == "savings":
                text_gen.add_savings(generated_img, data, generated_img)
            elif overlay_type == "badge":
                text_gen.add_badge(generated_img, data, generated_img)
            elif overlay_type == "comfort":
                text_gen.add_comfort_salary(generated_img, data, generated_img)
            elif overlay_type == "source":
                text_gen.add_source_disclosure(generated_img, data, generated_img)

            scene_images.append({"path": generated_img, "duration": scene["duration"]})
            print(f"   Done")
        else:
            print(f"   FAILED")

    # Create videos
    print(f"\nCreating video clips...")
    scene_videos = []
    for i, scene_img in enumerate(scene_images):
        scene_video = output_path / f"video_{i:02d}.mp4"
        cmd = [
            "ffmpeg", "-y", "-loop", "1", "-i", scene_img["path"],
            "-c:v", "libx264", "-profile:v", "high", "-level", "4.0",
            "-pix_fmt", "yuv420p", "-t", str(scene_img["duration"]),
            "-r", "30", "-s", f"{VIDEO_WIDTH}x{VIDEO_HEIGHT}",
            "-movflags", "+faststart", str(scene_video)
        ]
        subprocess.run(cmd, capture_output=True, check=True)
        scene_videos.append(str(scene_video))

    # Concatenate
    city_slug = city.lower().replace(' ', '_')
    final_mp4_silent = output_path / f"{city_slug}_{year}_short_silent.mp4"
    final_mp4 = output_path / f"{city_slug}_{year}_short.mp4"
    final_mov = output_path / f"{city_slug}_{year}_short.mov"

    print(f"Concatenating {len(scene_videos)} scenes...")
    ffmpeg.concatenate_videos(scene_videos, str(final_mp4_silent), transition="fade", transition_duration=0.3)

    # Add background music
    if BACKGROUND_MUSIC.exists():
        print(f"Adding background music...")
        add_audio_to_video(str(final_mp4_silent), str(BACKGROUND_MUSIC), str(final_mp4), volume=0.5)
        final_mp4_silent.unlink()  # Remove silent version
    else:
        print(f"[WARNING] Background music not found: {BACKGROUND_MUSIC}")
        final_mp4_silent.rename(final_mp4)

    print(f"Creating ProRes MOV...")
    subprocess.run([
        "ffmpeg", "-y", "-i", str(final_mp4),
        "-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le",
        "-c:a", "pcm_s16le",
        str(final_mov)
    ], capture_output=True, check=True)

    # Summary
    duration = ffmpeg.get_video_duration(str(final_mp4))
    mp4_size = final_mp4.stat().st_size / (1024 * 1024)
    mov_size = final_mov.stat().st_size / (1024 * 1024)

    print(f"\n{'=' * 60}")
    print("COMPLETE!")
    print(f"{'=' * 60}")
    print(f"\n{final_mp4.name}")
    print(f"   Duration: {duration:.1f}s | Size: {mp4_size:.1f} MB")
    print(f"\n{final_mov.name}")
    print(f"   Size: {mov_size:.1f} MB")
    print(f"\nOutput: {output_path}")

    return str(final_mp4)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate Cost of Living Short Video")
    parser.add_argument("data_file", help="Path to city data JSON file")
    parser.add_argument("--output", "-o", help="Output directory (optional)")

    args = parser.parse_args()
    generate_city_short(args.data_file, args.output)
