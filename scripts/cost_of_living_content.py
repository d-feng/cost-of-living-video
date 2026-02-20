#!/usr/bin/env python3
"""
Cost of Living Content Generator

Input a city name, search for cost of living data, and generate
video content with item-by-item cost breakdowns.
"""

import json
import os
import subprocess
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional
import re


@dataclass
class CostItem:
    """Single cost item with price and metadata."""
    category: str
    item: str
    price: float
    unit: str  # "per month", "per gallon", "per item", etc.
    source: str = ""
    notes: str = ""


@dataclass
class CityCostData:
    """Complete cost of living data for a city."""
    city: str
    state: str
    country: str
    timestamp: str
    currency: str = "USD"
    items: List[CostItem] = field(default_factory=list)
    summary: Dict[str, float] = field(default_factory=dict)
    cost_index: float = 100.0  # 100 = national average


@dataclass
class VideoScene:
    """Video scene definition with cost data overlay."""
    scene_type: str
    title: str
    items: List[CostItem]
    duration: int
    motion_prompt: str
    text_overlays: List[dict]


class CostOfLivingSearcher:
    """Search and aggregate cost of living data for cities."""

    # Default cost categories and items to search
    COST_CATEGORIES = {
        "housing": [
            {"item": "1-bedroom apartment (city center)", "unit": "per month"},
            {"item": "1-bedroom apartment (outside center)", "unit": "per month"},
            {"item": "3-bedroom apartment (city center)", "unit": "per month"},
            {"item": "Utilities (electricity, heating, water)", "unit": "per month"},
            {"item": "Internet (60 Mbps+)", "unit": "per month"},
        ],
        "food": [
            {"item": "Milk (1 gallon)", "unit": "per gallon"},
            {"item": "Bread (1 loaf)", "unit": "per loaf"},
            {"item": "Eggs (dozen)", "unit": "per dozen"},
            {"item": "Chicken breast (1 lb)", "unit": "per lb"},
            {"item": "Apples (1 lb)", "unit": "per lb"},
            {"item": "Restaurant meal (inexpensive)", "unit": "per meal"},
            {"item": "Restaurant meal (mid-range, 2 people)", "unit": "per meal"},
        ],
        "transportation": [
            {"item": "Monthly transit pass", "unit": "per month"},
            {"item": "Gasoline (1 gallon)", "unit": "per gallon"},
            {"item": "Taxi (1 mile)", "unit": "per mile"},
            {"item": "Uber/Lyft (5 mile trip)", "unit": "per trip"},
        ],
        "healthcare": [
            {"item": "Doctor visit (15 min)", "unit": "per visit"},
            {"item": "Prescription medication (generic)", "unit": "per prescription"},
            {"item": "Health insurance (individual)", "unit": "per month"},
        ],
        "utilities": [
            {"item": "Electricity", "unit": "per month"},
            {"item": "Natural gas", "unit": "per month"},
            {"item": "Water", "unit": "per month"},
            {"item": "Cell phone plan", "unit": "per month"},
        ],
        "entertainment": [
            {"item": "Movie ticket", "unit": "per ticket"},
            {"item": "Gym membership", "unit": "per month"},
            {"item": "Coffee (cappuccino)", "unit": "per cup"},
            {"item": "Beer (domestic, restaurant)", "unit": "per pint"},
        ]
    }

    # Approximate costs for major US cities (fallback data)
    # These would be replaced by real API/search data in production
    CITY_COST_DATA = {
        "new york city": {
            "state": "NY",
            "cost_index": 187,
            "housing": {
                "1-bedroom apartment (city center)": 3500,
                "1-bedroom apartment (outside center)": 2200,
                "3-bedroom apartment (city center)": 6500,
                "Utilities (electricity, heating, water)": 150,
                "Internet (60 Mbps+)": 65,
            },
            "food": {
                "Milk (1 gallon)": 5.50,
                "Bread (1 loaf)": 4.00,
                "Eggs (dozen)": 4.50,
                "Chicken breast (1 lb)": 8.00,
                "Apples (1 lb)": 3.50,
                "Restaurant meal (inexpensive)": 25,
                "Restaurant meal (mid-range, 2 people)": 120,
            },
            "transportation": {
                "Monthly transit pass": 132,
                "Gasoline (1 gallon)": 3.80,
                "Taxi (1 mile)": 3.50,
                "Uber/Lyft (5 mile trip)": 18,
            },
            "healthcare": {
                "Doctor visit (15 min)": 200,
                "Prescription medication (generic)": 15,
                "Health insurance (individual)": 650,
            },
            "utilities": {
                "Electricity": 90,
                "Natural gas": 40,
                "Water": 35,
                "Cell phone plan": 85,
            },
            "entertainment": {
                "Movie ticket": 18,
                "Gym membership": 95,
                "Coffee (cappuccino)": 5.50,
                "Beer (domestic, restaurant)": 9,
            }
        },
        "los angeles": {
            "state": "CA",
            "cost_index": 166,
            "housing": {
                "1-bedroom apartment (city center)": 2800,
                "1-bedroom apartment (outside center)": 1900,
                "3-bedroom apartment (city center)": 5200,
                "Utilities (electricity, heating, water)": 130,
                "Internet (60 Mbps+)": 70,
            },
            "food": {
                "Milk (1 gallon)": 4.80,
                "Bread (1 loaf)": 3.80,
                "Eggs (dozen)": 5.00,
                "Chicken breast (1 lb)": 7.50,
                "Apples (1 lb)": 3.00,
                "Restaurant meal (inexpensive)": 20,
                "Restaurant meal (mid-range, 2 people)": 90,
            },
            "transportation": {
                "Monthly transit pass": 100,
                "Gasoline (1 gallon)": 4.50,
                "Taxi (1 mile)": 3.00,
                "Uber/Lyft (5 mile trip)": 15,
            },
            "healthcare": {
                "Doctor visit (15 min)": 180,
                "Prescription medication (generic)": 12,
                "Health insurance (individual)": 580,
            },
            "utilities": {
                "Electricity": 100,
                "Natural gas": 35,
                "Water": 40,
                "Cell phone plan": 80,
            },
            "entertainment": {
                "Movie ticket": 16,
                "Gym membership": 55,
                "Coffee (cappuccino)": 5.00,
                "Beer (domestic, restaurant)": 8,
            }
        },
        "chicago": {
            "state": "IL",
            "cost_index": 107,
            "housing": {
                "1-bedroom apartment (city center)": 2100,
                "1-bedroom apartment (outside center)": 1400,
                "3-bedroom apartment (city center)": 3800,
                "Utilities (electricity, heating, water)": 120,
                "Internet (60 Mbps+)": 60,
            },
            "food": {
                "Milk (1 gallon)": 4.00,
                "Bread (1 loaf)": 3.20,
                "Eggs (dozen)": 3.80,
                "Chicken breast (1 lb)": 6.50,
                "Apples (1 lb)": 2.80,
                "Restaurant meal (inexpensive)": 18,
                "Restaurant meal (mid-range, 2 people)": 75,
            },
            "transportation": {
                "Monthly transit pass": 105,
                "Gasoline (1 gallon)": 3.60,
                "Taxi (1 mile)": 2.80,
                "Uber/Lyft (5 mile trip)": 12,
            },
            "healthcare": {
                "Doctor visit (15 min)": 160,
                "Prescription medication (generic)": 10,
                "Health insurance (individual)": 520,
            },
            "utilities": {
                "Electricity": 75,
                "Natural gas": 45,
                "Water": 30,
                "Cell phone plan": 75,
            },
            "entertainment": {
                "Movie ticket": 14,
                "Gym membership": 45,
                "Coffee (cappuccino)": 4.50,
                "Beer (domestic, restaurant)": 7,
            }
        },
        "austin": {
            "state": "TX",
            "cost_index": 103,
            "housing": {
                "1-bedroom apartment (city center)": 1900,
                "1-bedroom apartment (outside center)": 1400,
                "3-bedroom apartment (city center)": 3200,
                "Utilities (electricity, heating, water)": 140,
                "Internet (60 Mbps+)": 55,
            },
            "food": {
                "Milk (1 gallon)": 3.80,
                "Bread (1 loaf)": 3.00,
                "Eggs (dozen)": 3.50,
                "Chicken breast (1 lb)": 5.80,
                "Apples (1 lb)": 2.50,
                "Restaurant meal (inexpensive)": 16,
                "Restaurant meal (mid-range, 2 people)": 65,
            },
            "transportation": {
                "Monthly transit pass": 41,
                "Gasoline (1 gallon)": 3.20,
                "Taxi (1 mile)": 2.50,
                "Uber/Lyft (5 mile trip)": 10,
            },
            "healthcare": {
                "Doctor visit (15 min)": 150,
                "Prescription medication (generic)": 10,
                "Health insurance (individual)": 480,
            },
            "utilities": {
                "Electricity": 110,
                "Natural gas": 30,
                "Water": 35,
                "Cell phone plan": 70,
            },
            "entertainment": {
                "Movie ticket": 13,
                "Gym membership": 40,
                "Coffee (cappuccino)": 4.50,
                "Beer (domestic, restaurant)": 6,
            }
        },
        "miami": {
            "state": "FL",
            "cost_index": 123,
            "housing": {
                "1-bedroom apartment (city center)": 2400,
                "1-bedroom apartment (outside center)": 1700,
                "3-bedroom apartment (city center)": 4200,
                "Utilities (electricity, heating, water)": 135,
                "Internet (60 Mbps+)": 60,
            },
            "food": {
                "Milk (1 gallon)": 4.50,
                "Bread (1 loaf)": 3.50,
                "Eggs (dozen)": 4.00,
                "Chicken breast (1 lb)": 7.00,
                "Apples (1 lb)": 3.20,
                "Restaurant meal (inexpensive)": 20,
                "Restaurant meal (mid-range, 2 people)": 85,
            },
            "transportation": {
                "Monthly transit pass": 112,
                "Gasoline (1 gallon)": 3.50,
                "Taxi (1 mile)": 2.80,
                "Uber/Lyft (5 mile trip)": 14,
            },
            "healthcare": {
                "Doctor visit (15 min)": 170,
                "Prescription medication (generic)": 12,
                "Health insurance (individual)": 550,
            },
            "utilities": {
                "Electricity": 120,
                "Natural gas": 25,
                "Water": 35,
                "Cell phone plan": 75,
            },
            "entertainment": {
                "Movie ticket": 15,
                "Gym membership": 50,
                "Coffee (cappuccino)": 5.00,
                "Beer (domestic, restaurant)": 7,
            }
        }
    }

    def __init__(self):
        self.config_path = Path("~/.config/video-skills/config.json").expanduser()

    def search_city_costs(self, city: str) -> CityCostData:
        """
        Search for cost of living data for a city.

        In production, this would call web search APIs or cost-of-living APIs.
        Currently uses fallback data for demonstration.
        """
        city_lower = city.lower().strip()

        # Try to find in our data
        city_data = None
        matched_city = None

        for city_key, data in self.CITY_COST_DATA.items():
            if city_key in city_lower or city_lower in city_key:
                city_data = data
                matched_city = city_key.title()
                break

        if not city_data:
            # Return default/national average data
            print(f"[SEARCH] City '{city}' not found, using national average data")
            return self._get_national_average(city)

        print(f"[SEARCH] Found cost data for: {matched_city}")

        # Build CityCostData object
        items = []
        category_totals = {}

        for category, category_items in city_data.items():
            if category in ["state", "cost_index"]:
                continue

            category_total = 0
            for item_name, price in category_items.items():
                # Find unit from our category definitions
                unit = "per month"  # default
                for cat_def in self.COST_CATEGORIES.get(category, []):
                    if cat_def["item"] == item_name:
                        unit = cat_def["unit"]
                        break

                items.append(CostItem(
                    category=category,
                    item=item_name,
                    price=price,
                    unit=unit,
                    source="estimated"
                ))

                # Add to monthly total if applicable
                if "month" in unit:
                    category_total += price

            category_totals[category] = category_total

        return CityCostData(
            city=matched_city,
            state=city_data.get("state", ""),
            country="USA",
            timestamp=datetime.now().isoformat(),
            items=items,
            summary=category_totals,
            cost_index=city_data.get("cost_index", 100)
        )

    def _get_national_average(self, city: str) -> CityCostData:
        """Return national average cost data as fallback."""
        items = []
        for category, cat_items in self.COST_CATEGORIES.items():
            for item_def in cat_items:
                items.append(CostItem(
                    category=category,
                    item=item_def["item"],
                    price=0,  # Unknown
                    unit=item_def["unit"],
                    source="unknown",
                    notes="Data not available for this city"
                ))

        return CityCostData(
            city=city,
            state="",
            country="USA",
            timestamp=datetime.now().isoformat(),
            items=items,
            cost_index=100
        )

    def compare_cities(self, cities: List[str]) -> Dict[str, CityCostData]:
        """Get cost data for multiple cities for comparison."""
        results = {}
        for city in cities:
            results[city] = self.search_city_costs(city)
        return results


class VideoScriptGenerator:
    """Generate video scripts from cost of living data."""

    # Scene templates for each category
    SCENE_TEMPLATES = {
        "housing": {
            "scene_type": "housing",
            "motion_prompts": [
                "Aerial view of city skyline transitioning to apartment buildings",
                "Walking tour through apartment, camera moves room to room",
                "Close-up of 'For Rent' sign with price, zoom out to building"
            ],
            "title": "Housing Costs"
        },
        "food": {
            "scene_type": "grocery_store",
            "motion_prompts": [
                "Shopping cart moving through supermarket aisles",
                "Close-up of produce with price tags, camera pans across section",
                "Checkout counter, items being scanned with prices displayed"
            ],
            "title": "Food & Groceries"
        },
        "transportation": {
            "scene_type": "transportation",
            "motion_prompts": [
                "City traffic, buses and cars moving through streets",
                "Subway train arriving at platform, passengers boarding",
                "Gas station pump display showing price per gallon changing"
            ],
            "title": "Transportation"
        },
        "healthcare": {
            "scene_type": "healthcare",
            "motion_prompts": [
                "Hospital exterior, ambulance arriving",
                "Doctor's office waiting room, patients checking in",
                "Pharmacy counter, prescription being filled"
            ],
            "title": "Healthcare"
        },
        "utilities": {
            "scene_type": "utilities",
            "motion_prompts": [
                "Electric meter spinning on side of house",
                "Utility bills spread on table, close-up on amounts",
                "Person adjusting thermostat, display showing temperature"
            ],
            "title": "Utilities"
        },
        "entertainment": {
            "scene_type": "entertainment",
            "motion_prompts": [
                "City nightlife, restaurants and bars lit up",
                "Movie theater marquee, people buying tickets",
                "Coffee shop interior, barista making drinks"
            ],
            "title": "Entertainment"
        }
    }

    def __init__(self, cost_data: CityCostData):
        self.cost_data = cost_data

    def generate_video_script(self) -> List[VideoScene]:
        """Generate complete video script from cost data."""
        scenes = []

        # Intro scene
        scenes.append(self._create_intro_scene())

        # Category scenes
        categories_with_items = {}
        for item in self.cost_data.items:
            if item.category not in categories_with_items:
                categories_with_items[item.category] = []
            categories_with_items[item.category].append(item)

        for category, items in categories_with_items.items():
            if category in self.SCENE_TEMPLATES:
                scene = self._create_category_scene(category, items)
                scenes.append(scene)

        # Summary scene
        scenes.append(self._create_summary_scene())

        return scenes

    def _create_intro_scene(self) -> VideoScene:
        """Create introduction scene."""
        return VideoScene(
            scene_type="cityscape",
            title=f"Cost of Living in {self.cost_data.city}",
            items=[],
            duration=5,
            motion_prompt=f"Cinematic aerial view of {self.cost_data.city} skyline, golden hour lighting, slow zoom in",
            text_overlays=[
                {
                    "text": f"Cost of Living",
                    "position": "top",
                    "start": 0,
                    "duration": 2,
                    "font_size": 72
                },
                {
                    "text": f"{self.cost_data.city}, {self.cost_data.state}",
                    "position": "center",
                    "start": 1,
                    "duration": 3,
                    "font_size": 96
                },
                {
                    "text": f"Cost Index: {self.cost_data.cost_index} (US avg = 100)",
                    "position": "bottom",
                    "start": 3,
                    "duration": 2,
                    "font_size": 48
                }
            ]
        )

    def _create_category_scene(self, category: str, items: List[CostItem]) -> VideoScene:
        """Create scene for a cost category."""
        template = self.SCENE_TEMPLATES[category]

        # Build text overlays for each item
        overlays = [
            {
                "text": template["title"],
                "position": "top",
                "start": 0,
                "duration": 3,
                "font_size": 64
            }
        ]

        # Add price items as overlays
        start_time = 1
        for i, item in enumerate(items[:5]):  # Limit to 5 items per scene
            if item.price > 0:
                price_text = f"${item.price:,.2f}" if item.price >= 10 else f"${item.price:.2f}"
                overlays.append({
                    "text": f"{item.item}: {price_text} {item.unit}",
                    "position": "bottom",
                    "start": start_time + (i * 1.5),
                    "duration": 2,
                    "font_size": 42
                })

        # Calculate scene duration based on items
        duration = max(8, 3 + len(items) * 1.5)

        return VideoScene(
            scene_type=template["scene_type"],
            title=template["title"],
            items=items,
            duration=int(duration),
            motion_prompt=template["motion_prompts"][0],
            text_overlays=overlays
        )

    def _create_summary_scene(self) -> VideoScene:
        """Create summary scene with monthly totals."""
        # Calculate monthly total
        monthly_total = sum(self.cost_data.summary.values())

        overlays = [
            {
                "text": "Monthly Cost Summary",
                "position": "top",
                "start": 0,
                "duration": 6,
                "font_size": 64
            }
        ]

        # Add category totals
        start_time = 1
        for category, total in self.cost_data.summary.items():
            if total > 0:
                overlays.append({
                    "text": f"{category.title()}: ${total:,.0f}/mo",
                    "position": "center",
                    "start": start_time,
                    "duration": 1.5,
                    "font_size": 48
                })
                start_time += 1

        # Total
        overlays.append({
            "text": f"TOTAL: ${monthly_total:,.0f}/month",
            "position": "bottom",
            "start": start_time,
            "duration": 3,
            "font_size": 72
        })

        return VideoScene(
            scene_type="summary",
            title="Monthly Summary",
            items=[],
            duration=10,
            motion_prompt=f"Infographic style, numbers animating in sequence, {self.cost_data.city} cityscape in background",
            text_overlays=overlays
        )

    def export_script(self, output_path: str) -> str:
        """Export video script to JSON file."""
        scenes = self.generate_video_script()

        script_data = {
            "city": self.cost_data.city,
            "state": self.cost_data.state,
            "generated_at": datetime.now().isoformat(),
            "cost_index": self.cost_data.cost_index,
            "scenes": [
                {
                    "scene_type": s.scene_type,
                    "title": s.title,
                    "duration": s.duration,
                    "motion_prompt": s.motion_prompt,
                    "text_overlays": s.text_overlays,
                    "items": [
                        {
                            "category": item.category,
                            "name": item.item,
                            "price": item.price,
                            "unit": item.unit
                        }
                        for item in s.items
                    ]
                }
                for s in scenes
            ]
        }

        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        with open(output_file, 'w') as f:
            json.dump(script_data, f, indent=2)

        print(f"[SCRIPT] Exported video script to: {output_file}")
        return str(output_file)

    def print_script_summary(self):
        """Print human-readable script summary."""
        scenes = self.generate_video_script()

        print(f"\n{'='*60}")
        print(f"VIDEO SCRIPT: Cost of Living in {self.cost_data.city}")
        print(f"{'='*60}")
        print(f"Cost Index: {self.cost_data.cost_index} (US average = 100)")
        print(f"Total Scenes: {len(scenes)}")
        print(f"Total Duration: {sum(s.duration for s in scenes)} seconds")
        print(f"{'='*60}\n")

        for i, scene in enumerate(scenes, 1):
            print(f"SCENE {i}: {scene.title}")
            print(f"  Type: {scene.scene_type}")
            print(f"  Duration: {scene.duration}s")
            print(f"  Motion: {scene.motion_prompt[:60]}...")
            if scene.items:
                print(f"  Items:")
                for item in scene.items[:3]:
                    if item.price > 0:
                        print(f"    - {item.item}: ${item.price:,.2f} {item.unit}")
            print()


def generate_cost_of_living_video(city: str, output_dir: str = "~/Videos/cost-of-living"):
    """
    Main function to generate cost of living video for a city.

    Args:
        city: City name (e.g., "New York City", "Los Angeles")
        output_dir: Output directory for generated files

    Returns:
        Path to the video script file
    """
    from video_generator import CostOfLivingVideoGenerator, FFmpegIntegrator

    output_path = Path(output_dir).expanduser()
    output_path.mkdir(parents=True, exist_ok=True)

    # Step 1: Search for cost data
    print(f"\n[1/4] Searching cost of living data for: {city}")
    searcher = CostOfLivingSearcher()
    cost_data = searcher.search_city_costs(city)

    # Step 2: Generate video script
    print(f"\n[2/4] Generating video script...")
    script_gen = VideoScriptGenerator(cost_data)
    script_gen.print_script_summary()

    # Export script to JSON
    script_file = script_gen.export_script(
        str(output_path / f"{cost_data.city.lower().replace(' ', '_')}_script.json")
    )

    # Step 3: Generate video scenes
    print(f"\n[3/4] Generating video scenes...")
    scenes = script_gen.generate_video_script()

    video_generator = CostOfLivingVideoGenerator()

    # Convert VideoScene to format expected by video generator
    scene_configs = []
    for scene in scenes:
        scene_configs.append({
            "type": scene.scene_type,
            "shots": [
                {
                    "motion": scene.motion_prompt,
                    "duration": scene.duration
                }
            ]
        })

    # Step 4: Generate and concatenate final video
    print(f"\n[4/4] Creating final video with ffmpeg...")
    final_video = video_generator.generate_full_video(
        scenes=scene_configs,
        output_dir=str(output_path),
        final_output=f"{cost_data.city.lower().replace(' ', '_')}_cost_of_living.mp4"
    )

    print(f"\n{'='*60}")
    print(f"COMPLETE!")
    print(f"{'='*60}")
    print(f"Script: {script_file}")
    print(f"Video: {final_video}")
    print(f"{'='*60}\n")

    return script_file


# CLI interface
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Generate cost of living video content for a city"
    )
    parser.add_argument(
        "city",
        type=str,
        nargs="?",  # Make city optional
        default=None,
        help="City name (e.g., 'New York City', 'Los Angeles', 'Chicago')"
    )
    parser.add_argument(
        "--output", "-o",
        type=str,
        default="~/Videos/cost-of-living",
        help="Output directory"
    )
    parser.add_argument(
        "--script-only",
        action="store_true",
        help="Only generate script, don't create video"
    )
    parser.add_argument(
        "--compare",
        nargs="+",
        help="Compare multiple cities"
    )

    args = parser.parse_args()

    if not args.compare and not args.city:
        parser.error("city is required unless using --compare")

    if args.compare:
        # Compare multiple cities
        searcher = CostOfLivingSearcher()
        cities_data = searcher.compare_cities(args.compare)

        print("\nCITY COMPARISON")
        print("=" * 80)

        # Header
        print(f"{'Category':<25}", end="")
        for city in args.compare:
            print(f"{city:<15}", end="")
        print()
        print("-" * 80)

        # Get all categories
        categories = set()
        for data in cities_data.values():
            categories.update(data.summary.keys())

        for category in sorted(categories):
            print(f"{category.title():<25}", end="")
            for city in args.compare:
                total = cities_data[city].summary.get(category, 0)
                print(f"${total:<14,.0f}", end="")
            print()

        print("-" * 80)
        print(f"{'Cost Index':<25}", end="")
        for city in args.compare:
            idx = cities_data[city].cost_index
            print(f"{idx:<15}", end="")
        print()

    elif args.script_only:
        # Just generate and display script
        searcher = CostOfLivingSearcher()
        cost_data = searcher.search_city_costs(args.city)

        script_gen = VideoScriptGenerator(cost_data)
        script_gen.print_script_summary()

        output_path = Path(args.output).expanduser()
        script_gen.export_script(
            str(output_path / f"{cost_data.city.lower().replace(' ', '_')}_script.json")
        )
    else:
        # Full video generation
        generate_cost_of_living_video(args.city, args.output)
