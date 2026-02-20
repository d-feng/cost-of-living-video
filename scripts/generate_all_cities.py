#!/usr/bin/env python3
"""
Batch generate cost of living videos for all cities.
"""

import subprocess
import sys
from pathlib import Path

TEMPLATES_DIR = Path(__file__).parent.parent / "templates"
SCRIPT = Path(__file__).parent / "generate_city_short.py"

# Cities to generate (in order)
CITIES = [
    "houston_2026.json",
    "nyc_2026.json",
    "los_angeles_2026.json",
    "san_francisco_2026.json",
    "san_diego_2026.json",
    "chicago_2026.json",
    "austin_2026.json",
    "dallas_2026.json",
    "seattle_2026.json",
    "miami_2026.json",
]

def main():
    print("=" * 60)
    print("BATCH VIDEO GENERATION")
    print(f"Cities: {len(CITIES)}")
    print("=" * 60)

    results = []

    for i, city_file in enumerate(CITIES):
        template_path = TEMPLATES_DIR / city_file
        city_name = city_file.replace("_2026.json", "").replace("_", " ").title()

        print(f"\n{'='*60}")
        print(f"[{i+1}/{len(CITIES)}] Generating: {city_name}")
        print("=" * 60)

        if not template_path.exists():
            print(f"[ERROR] Template not found: {template_path}")
            results.append((city_name, "FAILED - Template not found"))
            continue

        try:
            result = subprocess.run(
                [sys.executable, str(SCRIPT), str(template_path)],
                check=True
            )
            results.append((city_name, "SUCCESS"))
        except subprocess.CalledProcessError as e:
            print(f"[ERROR] Failed to generate {city_name}: {e}")
            results.append((city_name, "FAILED"))

    # Summary
    print("\n" + "=" * 60)
    print("BATCH GENERATION COMPLETE")
    print("=" * 60)

    for city, status in results:
        emoji = "✅" if status == "SUCCESS" else "❌"
        print(f"  {emoji} {city}: {status}")

    success = sum(1 for _, s in results if s == "SUCCESS")
    print(f"\nTotal: {success}/{len(CITIES)} successful")

if __name__ == "__main__":
    main()
