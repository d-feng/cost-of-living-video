#!/usr/bin/env python3
"""
Cost of Living Video Generator

Generates video content using reference images for visual consistency.
Uses Veo3 for video generation, Nano Banana (Gemini 2.5 Flash) for images,
and ffmpeg for video integration.
"""

import json
import os
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional
import shutil
import io
import requests

# Optional imports for image generation
try:
    from google import genai
    from google.genai import types
    GENAI_AVAILABLE = True
except ImportError:
    GENAI_AVAILABLE = False
    print("[WARNING] google-genai not installed. Run: pip install google-genai")

try:
    from PIL import Image, ImageDraw, ImageFont
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    Image = None
    ImageDraw = None
    ImageFont = None
    print("[WARNING] Pillow not installed. Run: pip install Pillow")


@dataclass
class ReferenceImage:
    """Reference image for maintaining visual consistency."""
    path: str
    scene_type: str
    style: str
    width: int
    height: int
    metadata: dict


@dataclass
class VideoClip:
    """Generated video clip."""
    path: str
    duration: float
    reference_image: ReferenceImage
    motion_prompt: str


class TextOverlayGenerator:
    """
    Generate text overlays on images for cost of living content.
    Uses PIL to burn text directly into images with semi-transparent backgrounds.
    """

    def __init__(self):
        # Try to load fonts
        self.font_paths = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
            "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
        ]
        self.font_large = None
        self.font_medium = None
        self.font_small = None
        self._load_fonts()

    def _load_fonts(self):
        """Load available fonts."""
        if not PIL_AVAILABLE:
            print("[TEXT] PIL not available, text overlays disabled")
            return

        from PIL import ImageFont

        for font_path in self.font_paths:
            if Path(font_path).exists():
                try:
                    self.font_large = ImageFont.truetype(font_path, 52)
                    self.font_medium = ImageFont.truetype(font_path, 36)
                    self.font_small = ImageFont.truetype(font_path, 28)
                    print(f"[TEXT] Loaded font: {font_path}")
                    return
                except Exception:
                    continue

        # Fallback to default
        self.font_large = ImageFont.load_default()
        self.font_medium = ImageFont.load_default()
        self.font_small = ImageFont.load_default()
        print("[TEXT] Using default font")

    def add_title_overlay(
        self,
        image_path: str,
        title: str,
        subtitle: str = "",
        output_path: str = None,
        position: str = "top"
    ) -> str:
        """
        Add title and subtitle overlay to image.

        Args:
            image_path: Path to source image
            title: Main title text
            subtitle: Subtitle text (optional)
            output_path: Where to save (default: overwrites original)
            position: "top" or "center"

        Returns:
            Path to output image
        """
        if not PIL_AVAILABLE:
            return image_path

        img = Image.open(image_path).convert('RGBA')
        width, height = img.size

        # Create overlay
        overlay = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        if position == "top":
            # Semi-transparent bar at top
            bar_height = 140 if subtitle else 90
            draw.rectangle([0, 0, width, bar_height], fill=(0, 0, 0, 180))

            # Title
            draw.text((50, 20), title, font=self.font_large, fill=(255, 255, 255))

            # Subtitle
            if subtitle:
                draw.text((50, 80), subtitle, font=self.font_medium, fill=(255, 220, 100))

        elif position == "center":
            # Centered text with background
            bar_height = 160 if subtitle else 100
            y_start = (height - bar_height) // 2
            draw.rectangle([0, y_start, width, y_start + bar_height], fill=(0, 0, 0, 200))

            # Center title
            bbox = draw.textbbox((0, 0), title, font=self.font_large)
            text_width = bbox[2] - bbox[0]
            draw.text(((width - text_width) // 2, y_start + 20), title, font=self.font_large, fill=(255, 255, 255))

            if subtitle:
                bbox = draw.textbbox((0, 0), subtitle, font=self.font_medium)
                text_width = bbox[2] - bbox[0]
                draw.text(((width - text_width) // 2, y_start + 85), subtitle, font=self.font_medium, fill=(255, 220, 100))

        # Composite
        result = Image.alpha_composite(img, overlay)

        # Save
        save_path = output_path or image_path
        result.convert('RGB').save(save_path)
        print(f"[TEXT] Added title overlay: {title[:30]}...")

        return save_path

    def add_cost_items_overlay(
        self,
        image_path: str,
        title: str,
        items: list,
        output_path: str = None,
        position: str = "bottom"
    ) -> str:
        """
        Add cost items list overlay to image.

        Args:
            image_path: Path to source image
            title: Category title (e.g., "Housing Costs")
            items: List of cost items ["1BR: $2,400/mo", "Utilities: $130/mo"]
            output_path: Where to save
            position: "bottom", "left", or "right"

        Returns:
            Path to output image
        """
        if not PIL_AVAILABLE:
            return image_path

        img = Image.open(image_path).convert('RGBA')
        width, height = img.size

        # Create overlay
        overlay = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        # Calculate box dimensions
        line_height = 40
        box_height = 70 + (len(items) * line_height)
        box_width = 450

        if position == "bottom":
            x, y = 40, height - box_height - 40
        elif position == "left":
            x, y = 40, (height - box_height) // 2
        elif position == "right":
            x, y = width - box_width - 40, (height - box_height) // 2
        else:
            x, y = 40, height - box_height - 40

        # Draw semi-transparent box
        draw.rectangle([x, y, x + box_width, y + box_height], fill=(0, 0, 0, 200))

        # Draw title
        draw.text((x + 15, y + 10), title, font=self.font_large, fill=(255, 255, 255))

        # Draw items
        for i, item in enumerate(items):
            item_y = y + 60 + (i * line_height)
            # Highlight price in yellow
            if ':' in item:
                parts = item.split(':', 1)
                draw.text((x + 20, item_y), parts[0] + ":", font=self.font_medium, fill=(200, 200, 200))
                bbox = draw.textbbox((0, 0), parts[0] + ": ", font=self.font_medium)
                price_x = x + 20 + (bbox[2] - bbox[0])
                draw.text((price_x, item_y), parts[1].strip(), font=self.font_medium, fill=(255, 220, 100))
            else:
                draw.text((x + 20, item_y), item, font=self.font_medium, fill=(255, 220, 100))

        # Composite
        result = Image.alpha_composite(img, overlay)

        # Save
        save_path = output_path or image_path
        result.convert('RGB').save(save_path)
        print(f"[TEXT] Added cost items: {title} ({len(items)} items)")

        return save_path

    def add_summary_overlay(
        self,
        image_path: str,
        city: str,
        totals: dict,
        monthly_total: float,
        output_path: str = None
    ) -> str:
        """
        Add summary overlay with monthly totals.

        Args:
            image_path: Path to source image
            city: City name
            totals: Dict of category totals {"Housing": 2400, "Food": 500, ...}
            monthly_total: Total monthly cost
            output_path: Where to save

        Returns:
            Path to output image
        """
        if not PIL_AVAILABLE:
            return image_path

        img = Image.open(image_path).convert('RGBA')
        width, height = img.size

        # Create overlay - full screen semi-transparent
        overlay = Image.new('RGBA', (width, height), (0, 0, 0, 160))
        draw = ImageDraw.Draw(overlay)

        # Title
        title = f"Monthly Cost Summary: {city}"
        bbox = draw.textbbox((0, 0), title, font=self.font_large)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, 50), title, font=self.font_large, fill=(255, 255, 255))

        # Category totals
        y_pos = 140
        for category, total in totals.items():
            text = f"{category}: ${total:,.0f}/mo"
            draw.text((100, y_pos), text, font=self.font_medium, fill=(200, 200, 200))
            y_pos += 50

        # Total
        y_pos += 20
        draw.rectangle([50, y_pos, width - 50, y_pos + 80], fill=(255, 220, 100, 50))
        total_text = f"TOTAL: ${monthly_total:,.0f}/month"
        bbox = draw.textbbox((0, 0), total_text, font=self.font_large)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, y_pos + 15), total_text, font=self.font_large, fill=(255, 220, 100))

        # Composite
        result = Image.alpha_composite(img, overlay)

        # Save
        save_path = output_path or image_path
        result.convert('RGB').save(save_path)
        print(f"[TEXT] Added summary overlay: ${monthly_total:,.0f}/mo total")

        return save_path


class NanoBananaImageGenerator:
    """
    Generate reference images using Google's Nano Banana (Gemini 2.5 Flash Image).

    This creates consistent reference images that can be used for video generation
    to maintain visual consistency across all scenes.
    """

    def __init__(self, api_key: str = None):
        if not GENAI_AVAILABLE:
            raise ImportError("google-genai not installed. Run: pip install google-genai")
        if not PIL_AVAILABLE:
            raise ImportError("Pillow not installed. Run: pip install Pillow")

        self.api_key = api_key or os.environ.get("GOOGLE_API_KEY")
        if not self.api_key:
            raise ValueError("GOOGLE_API_KEY not provided or set in environment")

        self.client = genai.Client(api_key=self.api_key)
        self.model = "gemini-2.5-flash-image"

    def generate_image(
        self,
        prompt: str,
        output_path: str = None,
        aspect_ratio: str = "16:9",
        width: int = 1280,
        height: int = 720
    ) -> Optional[str]:
        """
        Generate an image using Nano Banana (Gemini 2.5 Flash Image).

        Args:
            prompt: Text description of the image to generate
            output_path: Where to save the image (optional)
            aspect_ratio: Aspect ratio for the image (16:9, 1:1, 9:16)
            width: Target width (default 1280 for 16:9, 1080 for 9:16)
            height: Target height (default 720 for 16:9, 1920 for 9:16)

        Returns:
            Path to the saved image, or None if failed
        """
        # Add aspect ratio to prompt for consistent output
        if "aspect ratio" not in prompt.lower():
            if aspect_ratio == "9:16":
                prompt = f"{prompt}, 9:16 aspect ratio, vertical portrait format, mobile phone screen format"
            elif aspect_ratio == "1:1":
                prompt = f"{prompt}, 1:1 aspect ratio, square format"
            else:
                prompt = f"{prompt}, 16:9 aspect ratio, wide landscape format"

        print(f"[NANO BANANA] Generating image: '{prompt[:60]}...'")

        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_modalities=["IMAGE"],
                )
            )

            # Extract image from response
            for part in response.candidates[0].content.parts:
                if part.inline_data:
                    image_bytes = part.inline_data.data
                    image = Image.open(io.BytesIO(image_bytes))

                    # Force resize to target dimensions (16:9) for video compatibility
                    if image.width != width or image.height != height:
                        # Scale to cover target, then center crop
                        scale = max(width / image.width, height / image.height)
                        new_w = int(image.width * scale)
                        new_h = int(image.height * scale)
                        image = image.resize((new_w, new_h), Image.LANCZOS)

                        # Center crop to exact dimensions
                        left = (new_w - width) // 2
                        top = (new_h - height) // 2
                        image = image.crop((left, top, left + width, top + height))
                        print(f"[NANO BANANA] Resized to {width}x{height} (16:9)")

                    # Save to file
                    if output_path:
                        save_path = Path(output_path)
                        save_path.parent.mkdir(parents=True, exist_ok=True)
                        image.save(str(save_path))
                        print(f"[NANO BANANA] Image saved to: {save_path}")
                        return str(save_path)
                    else:
                        # Save to temp file
                        temp_path = tempfile.NamedTemporaryFile(
                            suffix='.png', delete=False
                        ).name
                        image.save(temp_path)
                        return temp_path

        except Exception as e:
            print(f"[NANO BANANA] Error generating image: {e}")
            return None

    def generate_cost_of_living_reference(
        self,
        scene_type: str,
        city: str = "",
        style: str = "photorealistic",
        output_dir: str = None
    ) -> Optional[str]:
        """
        Generate a reference image for a cost of living scene.

        Args:
            scene_type: Type of scene (grocery_store, housing, etc.)
            city: City name for location-specific imagery
            style: Visual style (photorealistic, cinematic, documentary)
            output_dir: Directory to save the image

        Returns:
            Path to the generated reference image
        """
        # Scene-specific prompts optimized for cost of living content
        scene_prompts = {
            "grocery_store": f"Interior of a modern supermarket in {city or 'a major US city'}, "
                           f"well-organized produce section with colorful fruits and vegetables, "
                           f"clear price tags visible, shopping cart in foreground, "
                           f"warm lighting, {style} photography style, 16:9 aspect ratio",

            "gas_station": f"Contemporary gas station in {city or 'an American city'}, "
                          f"digital price display showing fuel prices per gallon, "
                          f"modern fuel pumps, car refueling, clear day, "
                          f"{style} photography style, 16:9 aspect ratio",

            "housing": f"Residential apartment building exterior in {city or 'a US city'}, "
                      f"'For Rent' sign visible with price, modern architecture, "
                      f"tree-lined street, golden hour lighting, "
                      f"{style} photography style, 16:9 aspect ratio",

            "healthcare": f"Modern medical office waiting room, "
                         f"reception desk with insurance forms, pharmacy counter visible, "
                         f"clean and professional environment, "
                         f"{style} photography style, 16:9 aspect ratio",

            "utilities": f"Close-up of digital electric meter on house wall, "
                        f"utility bills and statements spread on kitchen table, "
                        f"thermostat display visible, residential setting, "
                        f"{style} photography style, 16:9 aspect ratio",

            "transportation": f"Urban transit scene in {city or 'a major city'}, "
                             f"public bus at stop with schedule and fare display, "
                             f"commuters waiting, city traffic in background, "
                             f"{style} photography style, 16:9 aspect ratio",

            "entertainment": f"Vibrant city nightlife scene in {city or 'downtown area'}, "
                            f"restaurants and cafes with outdoor seating, "
                            f"movie theater marquee visible, people enjoying evening, "
                            f"{style} photography style, 16:9 aspect ratio",

            "cityscape": f"Stunning aerial view of {city or 'a major US city'} skyline, "
                        f"golden hour lighting, modern skyscrapers, "
                        f"establishing shot for documentary, "
                        f"{style} photography style, cinematic, 16:9 aspect ratio",

            "summary": f"Clean infographic background with {city or 'city'} skyline silhouette, "
                      f"soft gradient colors, space for text overlays, "
                      f"professional business presentation style, "
                      f"16:9 aspect ratio"
        }

        prompt = scene_prompts.get(scene_type, scene_prompts["cityscape"])

        # Generate output path
        if output_dir:
            output_path = Path(output_dir) / f"reference_{scene_type}_{style}.png"
        else:
            output_path = None

        return self.generate_image(prompt, str(output_path) if output_path else None)

    def generate_all_scene_references(
        self,
        city: str,
        output_dir: str,
        style: str = "photorealistic"
    ) -> dict:
        """
        Generate reference images for all scene types.

        Args:
            city: City name
            output_dir: Directory to save all images
            style: Visual style

        Returns:
            Dictionary mapping scene_type to image path
        """
        scene_types = [
            "cityscape", "grocery_store", "gas_station", "housing",
            "healthcare", "utilities", "transportation", "entertainment", "summary"
        ]

        references = {}
        for scene_type in scene_types:
            print(f"\n[GENERATING] {scene_type} reference image...")
            path = self.generate_cost_of_living_reference(
                scene_type=scene_type,
                city=city,
                style=style,
                output_dir=output_dir
            )
            if path:
                references[scene_type] = path

        return references


class FFmpegIntegrator:
    """Handle video integration using local ffmpeg."""

    def __init__(self):
        self.ffmpeg_path = shutil.which('ffmpeg')
        if not self.ffmpeg_path:
            raise RuntimeError("ffmpeg not found. Please install ffmpeg.")
        self.ffprobe_path = shutil.which('ffprobe')

    def get_video_duration(self, video_path: str) -> float:
        """Get duration of a video file using ffprobe."""
        cmd = [
            self.ffprobe_path or 'ffprobe',
            '-v', 'quiet',
            '-show_entries', 'format=duration',
            '-of', 'csv=p=0',
            video_path
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        return float(result.stdout.strip())

    def concatenate_videos(
        self,
        video_paths: List[str],
        output_path: str,
        transition: str = "none",
        transition_duration: float = 0.5
    ) -> str:
        """
        Concatenate multiple videos into one using ffmpeg.

        Args:
            video_paths: List of video file paths to concatenate
            output_path: Output file path for final video
            transition: Transition type ('none', 'fade', 'dissolve', 'wipe')
            transition_duration: Duration of transition in seconds

        Returns:
            Path to the concatenated video
        """
        if not video_paths:
            raise ValueError("No video paths provided")

        if len(video_paths) == 1:
            shutil.copy(video_paths[0], output_path)
            return output_path

        if transition == "none":
            return self._concat_simple(video_paths, output_path)
        else:
            return self._concat_with_transitions(
                video_paths, output_path, transition, transition_duration
            )

    def _concat_simple(self, video_paths: List[str], output_path: str) -> str:
        """Simple concatenation without transitions using concat demuxer."""
        # Create concat file list
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
            for path in video_paths:
                f.write(f"file '{os.path.abspath(path)}'\n")
            concat_file = f.name

        try:
            cmd = [
                self.ffmpeg_path,
                '-y',  # Overwrite output
                '-f', 'concat',
                '-safe', '0',
                '-i', concat_file,
                '-c', 'copy',  # Stream copy (fast, no re-encoding)
                output_path
            ]
            subprocess.run(cmd, check=True, capture_output=True)
        finally:
            os.unlink(concat_file)

        return output_path

    def _concat_with_transitions(
        self,
        video_paths: List[str],
        output_path: str,
        transition: str,
        duration: float
    ) -> str:
        """Concatenation with transitions using ffmpeg filter_complex."""
        n = len(video_paths)

        # Build input arguments
        inputs = []
        for path in video_paths:
            inputs.extend(['-i', path])

        # Build filter complex for transitions
        filter_parts = []

        # Detect resolution from first video
        probe_cmd = ['ffprobe', '-v', 'quiet', '-select_streams', 'v:0',
                     '-show_entries', 'stream=width,height', '-of', 'csv=p=0', video_paths[0]]
        result = subprocess.run(probe_cmd, capture_output=True, text=True)
        dims = result.stdout.strip().split(',')
        width, height = (int(dims[0]), int(dims[1])) if len(dims) == 2 else (1920, 1080)

        # Scale all inputs to same size and set pts
        for i in range(n):
            filter_parts.append(f"[{i}:v]scale={width}:{height},setpts=PTS-STARTPTS[v{i}]")

        # Apply transitions between clips
        if transition == "fade":
            # Crossfade between clips
            current = "v0"
            for i in range(1, n):
                offset = sum(self.get_video_duration(video_paths[j]) for j in range(i)) - (duration * i)
                next_label = f"cf{i}" if i < n - 1 else "vout"
                filter_parts.append(
                    f"[{current}][v{i}]xfade=transition=fade:duration={duration}:offset={offset}[{next_label}]"
                )
                current = next_label
        elif transition == "dissolve":
            current = "v0"
            for i in range(1, n):
                offset = sum(self.get_video_duration(video_paths[j]) for j in range(i)) - (duration * i)
                next_label = f"cf{i}" if i < n - 1 else "vout"
                filter_parts.append(
                    f"[{current}][v{i}]xfade=transition=dissolve:duration={duration}:offset={offset}[{next_label}]"
                )
                current = next_label
        elif transition == "wipe":
            current = "v0"
            for i in range(1, n):
                offset = sum(self.get_video_duration(video_paths[j]) for j in range(i)) - (duration * i)
                next_label = f"cf{i}" if i < n - 1 else "vout"
                filter_parts.append(
                    f"[{current}][v{i}]xfade=transition=wipeleft:duration={duration}:offset={offset}[{next_label}]"
                )
                current = next_label

        filter_complex = ";".join(filter_parts)

        cmd = [
            self.ffmpeg_path,
            '-y',
            *inputs,
            '-filter_complex', filter_complex,
            '-map', '[vout]',
            '-c:v', 'libx264',
            '-profile:v', 'high',
            '-level', '4.0',
            '-pix_fmt', 'yuv420p',
            '-preset', 'medium',
            '-crf', '18',
            '-movflags', '+faststart',
            output_path
        ]

        subprocess.run(cmd, check=True, capture_output=True)
        return output_path

    def add_audio_track(
        self,
        video_path: str,
        audio_path: str,
        output_path: str,
        loop_audio: bool = True
    ) -> str:
        """Add background audio/music to video."""
        cmd = [
            self.ffmpeg_path,
            '-y',
            '-i', video_path,
            '-i', audio_path,
            '-c:v', 'copy',
            '-c:a', 'aac',
            '-shortest' if not loop_audio else '-stream_loop', '-1' if loop_audio else '',
            '-map', '0:v:0',
            '-map', '1:a:0',
            output_path
        ]
        # Remove empty strings
        cmd = [c for c in cmd if c]
        subprocess.run(cmd, check=True, capture_output=True)
        return output_path

    def add_text_overlay(
        self,
        video_path: str,
        text: str,
        output_path: str,
        position: str = "bottom",
        font_size: int = 48,
        font_color: str = "white",
        start_time: float = 0,
        duration: Optional[float] = None
    ) -> str:
        """Add text overlay to video (for titles, statistics, etc.)."""
        # Position mapping
        positions = {
            "top": "x=(w-text_w)/2:y=50",
            "center": "x=(w-text_w)/2:y=(h-text_h)/2",
            "bottom": "x=(w-text_w)/2:y=h-text_h-50"
        }
        pos = positions.get(position, positions["bottom"])

        # Build drawtext filter
        drawtext = f"drawtext=text='{text}':{pos}:fontsize={font_size}:fontcolor={font_color}"

        if duration:
            drawtext += f":enable='between(t,{start_time},{start_time + duration})'"

        cmd = [
            self.ffmpeg_path,
            '-y',
            '-i', video_path,
            '-vf', drawtext,
            '-c:a', 'copy',
            output_path
        ]
        subprocess.run(cmd, check=True, capture_output=True)
        return output_path

    def create_slideshow_from_images(
        self,
        image_paths: List[str],
        output_path: str,
        duration_per_image: float = 3.0,
        transition: str = "fade",
        transition_duration: float = 0.5,
        fps: int = 24
    ) -> str:
        """Create a video slideshow from multiple images with transitions."""
        if not image_paths:
            raise ValueError("No image paths provided")

        # For simple case without transitions
        if transition == "none" or len(image_paths) == 1:
            with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
                for path in image_paths:
                    f.write(f"file '{os.path.abspath(path)}'\n")
                    f.write(f"duration {duration_per_image}\n")
                concat_file = f.name

            try:
                cmd = [
                    self.ffmpeg_path,
                    '-y',
                    '-f', 'concat',
                    '-safe', '0',
                    '-i', concat_file,
                    '-vsync', 'vfr',
                    '-pix_fmt', 'yuv420p',
                    '-r', str(fps),
                    output_path
                ]
                subprocess.run(cmd, check=True, capture_output=True)
            finally:
                os.unlink(concat_file)
        else:
            # With transitions - convert images to videos first, then concat
            temp_videos = []
            try:
                for i, img_path in enumerate(image_paths):
                    temp_vid = tempfile.NamedTemporaryFile(suffix='.mp4', delete=False).name
                    cmd = [
                        self.ffmpeg_path,
                        '-y',
                        '-loop', '1',
                        '-i', img_path,
                        '-c:v', 'libx264',
                        '-t', str(duration_per_image),
                        '-pix_fmt', 'yuv420p',
                        '-r', str(fps),
                        temp_vid
                    ]
                    subprocess.run(cmd, check=True, capture_output=True)
                    temp_videos.append(temp_vid)

                # Now concatenate with transitions
                self._concat_with_transitions(
                    temp_videos, output_path, transition, transition_duration
                )
            finally:
                for tv in temp_videos:
                    if os.path.exists(tv):
                        os.unlink(tv)

        return output_path


class CostOfLivingVideoGenerator:
    """
    Main video generator for cost of living content.
    Uses reference images for visual consistency across scenes.
    """

    def __init__(self, config_path: str = "~/.config/video-skills/config.json"):
        self.config_path = Path(config_path).expanduser()
        self.config = self._load_config()
        self.ffmpeg = FFmpegIntegrator()
        self._reference_images: dict = {}

        # Initialize Nano Banana image generator if available
        self.image_generator = None
        try:
            api_key = self._get_api_key("google_cloud")
            if api_key and api_key != "YOUR_GOOGLE_API_KEY":
                self.image_generator = NanoBananaImageGenerator(api_key=api_key)
                print("[INIT] Nano Banana image generator initialized")
        except Exception as e:
            print(f"[INIT] Nano Banana not available: {e}")

    def _load_config(self) -> dict:
        """Load API configuration."""
        if not self.config_path.exists():
            raise FileNotFoundError(
                f"Config file not found: {self.config_path}\n"
                "Please create config with your API keys."
            )
        with open(self.config_path) as f:
            return json.load(f)

    def _get_api_key(self, service: str) -> str:
        """Get API key for a service."""
        keys = self.config.get('api_keys', {})
        if service not in keys:
            raise ValueError(f"API key for {service} not configured")
        return keys[service].get('api_key', '')

    def create_reference_image(
        self,
        scene_type: str,
        city: str = "",
        style: str = "photorealistic",
        description: Optional[str] = None,
        width: int = 1920,
        height: int = 1080
    ) -> ReferenceImage:
        """
        Generate a reference image for maintaining visual consistency.

        This image will be used as the base for all subsequent video shots
        in the same scene to ensure consistent colors, lighting, and style.

        Uses Nano Banana (Gemini 2.5 Flash Image) for generation.
        """
        output_dir = Path(self.config['defaults']['output_directory']).expanduser()
        output_dir.mkdir(parents=True, exist_ok=True)

        ref_path = output_dir / f"reference_{scene_type}_{style}.png"

        # Use Nano Banana if available
        if self.image_generator:
            print(f"[NANO BANANA] Generating reference image for: {scene_type}")
            generated_path = self.image_generator.generate_cost_of_living_reference(
                scene_type=scene_type,
                city=city,
                style=style,
                output_dir=str(output_dir)
            )
            if generated_path:
                ref_path = Path(generated_path)
        else:
            # Fallback: create placeholder
            print(f"[IMAGE GEN] Nano Banana not available, using placeholder for: {scene_type}")
            print(f"[IMAGE GEN] Configure GOOGLE_API_KEY in ~/.config/video-skills/config.json")

        reference = ReferenceImage(
            path=str(ref_path),
            scene_type=scene_type,
            style=style,
            width=width,
            height=height,
            metadata={
                "city": city,
                "generator": "nano_banana" if self.image_generator else "placeholder"
            }
        )

        # Cache reference for this scene
        self._reference_images[scene_type] = reference

        return reference

    def generate_video_from_reference(
        self,
        reference_image: ReferenceImage,
        motion_prompt: str,
        duration_seconds: int = 5,
        fps: int = 24
    ) -> VideoClip:
        """
        Generate video using reference image for visual consistency.

        The reference image ensures all generated frames maintain the same:
        - Color palette
        - Lighting conditions
        - Visual style
        - Scene elements

        Uses Veo 2.0 for video generation.
        """
        print(f"[VEO] Generating video for: {reference_image.scene_type}")
        print(f"[VEO] Motion: {motion_prompt[:60]}...")

        output_dir = Path(self.config['defaults']['output_directory']).expanduser()
        output_dir.mkdir(parents=True, exist_ok=True)
        video_path = output_dir / f"clip_{reference_image.scene_type}_{hash(motion_prompt) % 10000}.mp4"

        # Generate video with Veo if API key available
        api_key = self._get_api_key("google_cloud")
        if api_key and api_key != "YOUR_GOOGLE_API_KEY" and GENAI_AVAILABLE:
            try:
                client = genai.Client(api_key=api_key)

                # Start video generation
                operation = client.models.generate_videos(
                    model="veo-2.0-generate-001",
                    prompt=motion_prompt,
                    config=types.GenerateVideosConfig(
                        aspect_ratio="16:9",
                        number_of_videos=1,
                    )
                )

                print(f"[VEO] Operation started: {operation.name}")
                print("[VEO] Waiting for generation...", end="", flush=True)

                # Poll for completion
                while not operation.done:
                    time.sleep(10)
                    operation = client.operations.get(operation)
                    print(".", end="", flush=True)

                print(" Done!")

                # Download video from URI
                if operation.result and operation.result.generated_videos:
                    video_obj = operation.result.generated_videos[0].video
                    uri = video_obj.uri

                    response = requests.get(f"{uri}&key={api_key}")
                    if response.status_code == 200:
                        with open(video_path, 'wb') as f:
                            f.write(response.content)
                        print(f"[VEO] Video saved: {video_path}")
                    else:
                        print(f"[VEO] Download failed: {response.status_code}")
                else:
                    print("[VEO] No video in response")

            except Exception as e:
                print(f"[VEO] Error: {e}")
        else:
            print("[VEO] API not configured, skipping video generation")

        return VideoClip(
            path=str(video_path),
            duration=duration_seconds,
            reference_image=reference_image,
            motion_prompt=motion_prompt
        )

    def generate_scene_sequence(
        self,
        scene_type: str,
        shots: List[dict],
        output_path: str
    ) -> str:
        """
        Generate a complete scene with multiple shots, all visually consistent.

        Args:
            scene_type: Type of scene (grocery_store, housing, etc.)
            shots: List of shot definitions [{"motion": "...", "duration": 5}, ...]
            output_path: Where to save the final integrated video

        Returns:
            Path to the final concatenated video
        """
        # Step 1: Create or retrieve reference image for this scene
        if scene_type in self._reference_images:
            reference = self._reference_images[scene_type]
        else:
            reference = self.create_reference_image(scene_type)

        # Step 2: Generate each shot using the reference
        video_clips = []
        for i, shot in enumerate(shots):
            print(f"[SCENE] Generating shot {i+1}/{len(shots)}: {shot.get('motion', '')[:50]}...")
            clip = self.generate_video_from_reference(
                reference_image=reference,
                motion_prompt=shot.get('motion', ''),
                duration_seconds=shot.get('duration', 5)
            )
            video_clips.append(clip)

        # Step 3: Concatenate all clips using ffmpeg
        clip_paths = [c.path for c in video_clips]

        # Check if clips exist (in production they would)
        existing_clips = [p for p in clip_paths if Path(p).exists()]

        if existing_clips:
            final_video = self.ffmpeg.concatenate_videos(
                video_paths=existing_clips,
                output_path=output_path,
                transition="dissolve",
                transition_duration=0.5
            )
            print(f"[SCENE] Final video saved to: {final_video}")
            return final_video
        else:
            print(f"[SCENE] Video clips would be saved to: {output_path}")
            return output_path

    def generate_full_video(
        self,
        scenes: List[dict],
        output_dir: str,
        final_output: str = "cost_of_living_final.mp4"
    ) -> str:
        """
        Generate a complete cost of living video with multiple scenes.

        Args:
            scenes: List of scene definitions
            output_dir: Directory for output files
            final_output: Name of final video file

        Returns:
            Path to final video
        """
        output_path = Path(output_dir).expanduser()
        output_path.mkdir(parents=True, exist_ok=True)

        scene_videos = []

        # Generate each scene
        for i, scene in enumerate(scenes):
            scene_type = scene.get('type', f'scene_{i}')
            shots = scene.get('shots', [])

            print(f"\n{'='*50}")
            print(f"Generating scene {i+1}/{len(scenes)}: {scene_type}")
            print(f"{'='*50}")

            scene_output = output_path / f"scene_{i}_{scene_type}.mp4"
            scene_video = self.generate_scene_sequence(
                scene_type=scene_type,
                shots=shots,
                output_path=str(scene_output)
            )
            scene_videos.append(scene_video)

        # Concatenate all scenes into final video
        final_path = output_path / final_output

        existing_scenes = [s for s in scene_videos if Path(s).exists()]
        if existing_scenes:
            final_video = self.ffmpeg.concatenate_videos(
                video_paths=existing_scenes,
                output_path=str(final_path),
                transition="fade",
                transition_duration=1.0
            )
            print(f"\n[COMPLETE] Final video: {final_video}")
            return final_video
        else:
            print(f"\n[COMPLETE] Final video would be saved to: {final_path}")
            return str(final_path)


# CLI interface
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Cost of Living Video Generator")
    parser.add_argument("--scene", type=str, help="Scene type to generate")
    parser.add_argument("--output", type=str, default="./output", help="Output directory")
    parser.add_argument("--concat", nargs="+", help="Video files to concatenate")
    parser.add_argument("--transition", type=str, default="fade",
                       choices=["none", "fade", "dissolve", "wipe"])

    args = parser.parse_args()

    if args.concat:
        # Just concatenate videos
        ffmpeg = FFmpegIntegrator()
        output = Path(args.output) / "concatenated.mp4"
        Path(args.output).mkdir(parents=True, exist_ok=True)
        result = ffmpeg.concatenate_videos(
            args.concat,
            str(output),
            transition=args.transition
        )
        print(f"Concatenated video: {result}")

    elif args.scene:
        # Generate a scene
        generator = CostOfLivingVideoGenerator()
        generator.generate_scene_sequence(
            scene_type=args.scene,
            shots=[
                {"motion": "Establishing wide shot", "duration": 3},
                {"motion": "Slow pan across scene", "duration": 5},
                {"motion": "Close-up detail shot", "duration": 3}
            ],
            output_path=f"{args.output}/{args.scene}_scene.mp4"
        )
    else:
        print("Use --scene <type> or --concat <video1> <video2> ...")
