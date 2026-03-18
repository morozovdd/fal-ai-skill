# fal.ai Skills for Claude Code

Claude Code marketplace plugin for [fal.ai](https://fal.ai) — generate images, videos, audio, 3D models, and more directly from Claude Code.

Based on the official [fal-ai-community/skills](https://github.com/fal-ai-community/skills) by the fal.ai team.

## Installation

### 1. Add the marketplace

```bash
claude plugin marketplace add morozovdd/fal-ai-claude-code
```

### 2. Install the plugin

```bash
claude plugin install fal-ai
```

### 3. Set your API key

Get a key at [fal.ai/dashboard/keys](https://fal.ai/dashboard/keys), then add it to your Claude Code settings:

```bash
# Option 1: via environment
export FAL_KEY=your_key_here

# Option 2: via the built-in setup skill
# Just ask Claude: "set up my fal.ai API key"
```

## Skills Included

| Skill | Description |
|-------|-------------|
| **fal-generate** | Generate images and videos with any fal.ai model (queue support, model search, schema inspection) |
| **fal-image-edit** | Edit images — style transfer, object removal, background changes, inpainting |
| **fal-audio** | Text-to-speech and speech-to-text |
| **fal-upscale** | Upscale and enhance image resolution |
| **fal-kling-o3** | Kling O3 — highest quality photorealistic images and video editing |
| **fal-realtime** | Real-time image generation (~0.3s per image) |
| **fal-video-edit** | Edit videos — remix, upscale, remove background, add audio |
| **fal-lip-sync** | Talking head videos, lip sync, live portrait animation |
| **fal-3d** | Text/image to 3D model generation |
| **fal-vision** | Image analysis — segment, detect, OCR, describe |
| **fal-restore** | Restore image quality — deblur, denoise, fix faces |
| **fal-tryon** | Virtual clothing try-on |
| **fal-train** | Train custom LoRA models |
| **fal-platform** | Pricing, usage tracking, cost estimation, API key setup |
| **fal-workflow** | Create multi-step model pipelines |

## Usage

Once installed, just ask Claude naturally:

- "Generate an image of a sunset over mountains"
- "Turn this photo into anime style"
- "Create a video from this image"
- "Upscale this image to 4x"
- "What's in this image?"
- "How much would it cost to generate 100 images?"

## Credits

All skills are from the [fal-ai-community/skills](https://github.com/fal-ai-community/skills) repository by the [fal.ai](https://fal.ai) team. This repo packages them as a Claude Code marketplace plugin.

## License

MIT
