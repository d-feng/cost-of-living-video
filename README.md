# Cost of Living Video Generator

Generate professional short-form video content about cost of living across US cities. Uses AI-powered image generation (Gemini 2.5 Flash / Nano Banana) and video generation (Google Veo) with ffmpeg for post-production.

## Features

- **AI Image Generation** - Reference images via Nano Banana (Gemini 2.5 Flash Image) for visual consistency
- **Video Generation** - Scene-based video creation via Google Veo
- **Text Overlays** - Automated cost data overlays with PIL/Pillow
- **FFmpeg Integration** - Video concatenation, transitions, audio mixing
- **10 US Cities** - Pre-built templates with real cost data (2026 projections)
- **Vertical Shorts** - Optimized for YouTube Shorts, TikTok, and Reels (9:16)

## Quick Start

### 1. Install Dependencies

```bash
pip install google-genai Pillow
```

FFmpeg is also required:
```bash
# Ubuntu/Debian
sudo apt install ffmpeg

# macOS
brew install ffmpeg
```

### 2. Configure API Keys

```bash
cp config/config.example.json ~/.config/video-skills/config.json
# Edit the file and add your Google API key
```

### 3. Generate a Video

```bash
# Generate a 30s short for any city with pre-built data
python scripts/generate_city_short.py templates/houston_2026.json

# Generate for all cities
python scripts/generate_all_cities.py

# Generate using the content pipeline (search + script + video)
python scripts/cost_of_living_content.py "New York City"

# Script only (no video generation)
python scripts/cost_of_living_content.py "Los Angeles" --script-only
```

## Project Structure

```
cost-of-living-video/
├── scripts/
│   ├── video_generator.py          # Core: image gen, ffmpeg, video pipeline
│   ├── cost_of_living_content.py   # Content: city data search + script generation
│   ├── generate_city_short.py      # Short video generator (9:16 vertical)
│   ├── generate_all_cities.py      # Batch generation for all cities
│   └── test_30s_short.py           # Test script (Seattle example)
├── templates/
│   ├── city_data_template.json     # Template for adding new cities
│   ├── houston_2026.json           # Houston cost data
│   ├── nyc_2026.json               # New York City cost data
│   ├── los_angeles_2026.json       # Los Angeles cost data
│   ├── san_francisco_2026.json     # San Francisco cost data
│   ├── chicago_2026.json           # Chicago cost data
│   ├── austin_2026.json            # Austin cost data
│   ├── dallas_2026.json            # Dallas cost data
│   ├── seattle_2026.json           # Seattle cost data
│   ├── miami_2026.json             # Miami cost data
│   └── san_diego_2026.json         # San Diego cost data
├── prompts/
│   ├── Cost_of_Living_Short_30s_Compact_Template.md
│   └── Houston_Cost_of_Living_2026_30s_Short.md
├── assets/
│   └── audio/                      # Background music tracks
├── config/
│   └── config.example.json         # API key configuration template
└── README.md
```

## Available Cities

| City | State | Salary | Savings | Badge |
|------|-------|--------|---------|-------|
| Houston | TX | $60K | 14% | Tight |
| New York City | NY | $75K | -2% | Risky |
| Los Angeles | CA | $70K | 0% | Risky |
| San Francisco | CA | $95K | 10% | Tight |
| Chicago | IL | $65K | 24% | Tight |
| Austin | TX | $65K | 18% | Tight |
| Dallas | TX | $62K | 19% | Tight |
| Seattle | WA | $80K | 19% | Tight |
| Miami | FL | $58K | -5% | Risky |
| San Diego | CA | $70K | 5% | Risky |

## Adding a New City

1. Copy `templates/city_data_template.json` to `templates/your_city_2026.json`
2. Fill in income, taxes, expenses, and video prompts
3. Run `python scripts/generate_city_short.py templates/your_city_2026.json`

## Video Output

Each generated video includes scenes for:
1. Hook (city skyline + salary question)
2. Income & taxes breakdown
3. Take-home pay
4. Housing, utilities, food, transportation, lifestyle costs
5. Total expenses & savings
6. Financial health badge
7. Comfort salary + jobs
8. Data source disclosure

Output formats: MP4 (H.264) and MOV (ProRes).

## License

MIT
