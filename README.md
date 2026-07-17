# Stock Studio — an AI stock-image assembly line

Turn a plain list of topics into a folder full of crisp, upscaled, 16:9
images that are ready to ship to Adobe Stock — all on autopilot.

Feed it words like `architecture`, `water splash`, or `AI chatbot` and it will
write the prompts, generate the art, slice the grids, sharpen everything with
RealESRGAN, and (if you ask nicely) push the finished PNGs straight up your
Adobe Stock contributor SFTP. You bring the ideas; the pipeline does the
schlep.

> Fair warning: this is a personal automation toolkit. Generating stock imagery
> at scale is only as good as the topics and taste you give it — quality in,
> quality out.

---

## What it does, step by step

1. **Prompting** (`ai.py`) — each topic becomes a rich, generation-ready
   Midjourney prompt (mood + photographic style + 16:9 params). Works offline
   with a built-in template engine; opt into a real LLM if you'd rather.
2. **Generation** (`api.py`) — submits every prompt to the RapidAPI
   "Midjourney experience" endpoint and collects the task ids, then polls for
   the finished grid image URLs.
3. **Slicing** (`grid.py`) — downloads each 2×2 grid and chops it into four
   standalone images, keeping a dated backup of every quadrant.
4. **Upscaling** (`upscale.py`) — runs each image through RealESRGAN (x2/x4/x8)
   and crops to a clean 16:9 aspect ratio.
5. **Delivery** (`upload.py`) — uploads the results to your Adobe Stock
   contributor SFTP, with a local cache so nothing gets sent twice.
6. **Pings** (`notifications.py`) — optional webhook shouts so you know where
   the run is without babysitting the terminal.

The whole thing is stitched together by `main.py`.

---

## Prerequisites

- **Python 3.9+** (`python3 --version`)
- **pip** and the ability to create a virtual environment
- A **RapidAPI** subscription to the *Midjourney experience* API (for the key)
- An **Adobe Stock contributor** account (only needed for the upload step)
- Roughly **2 GB free disk** if you plan to run the RealESRGAN upscaler
  (Torch + model weights are chunky)

---

## Install (copy-paste friendly)

```bash
# 1. Clone
git clone https://github.com/waleedsworld/adobe.git
cd adobe

# 2. Create and activate a virtual environment
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure your secrets
cp .env.example .env
# now open .env and fill in your keys
```

That's it. Nothing sensitive lives in the code — every credential is read from
your `.env` (see `config.py`).

### The RealESRGAN weights

The upscaler downloads model weights into a `weights/` folder the first time it
runs. If you only want to test prompting and grid-slicing, you can skip the
Torch install and just avoid running the upscale step.

---

## Run it

```bash
source venv/bin/activate
python main.py           # runs the full generate -> slice -> upscale flow
```

When the run finishes, ship the results:

```bash
python upload.py         # pushes results/ to Adobe Stock over SFTP
```

Want to peek at what the prompt engine produces without spending an API call?

```bash
python ai.py
```

```
       'architecture' -> serene architecture, cinematic lighting, ultra detailed, 8k, ... --ar 16:9 --v 6 --style raw --quality 2
       'water splash' -> elegant water splash, studio lighting, high dynamic range, ... --ar 16:9 --v 6 --style raw --quality 2
```

---

## Configuration cheat-sheet

Everything is driven by environment variables (see `.env.example`):

| Variable | What it's for |
| --- | --- |
| `RAPIDAPI_KEY` | Your RapidAPI key for image generation |
| `RAPIDAPI_HOST` | API host (defaults to the Midjourney-experience host) |
| `ADOBE_SFTP_HOST` / `_PORT` / `_USER` / `_PASSWORD` | Adobe Stock contributor SFTP login |
| `NOTIFY_WEBHOOK_URL` | Optional webhook for progress pings |
| `MODEL_SCALE` | Upscale factor: `2`, `4`, or `8` |
| `PROMPT_BACKEND` + `OPENAI_*` | Optional: use an LLM to write prompts |

Change the topics you generate for by editing the `CATEGORIES` list at the top
of `main.py`.

---

## Live demo

Live demo — deploying soon. (This is a batch/CLI pipeline, not a hosted web
app, so there's nothing to click — but the commands above run it end to end.)

---

## Project layout

```
adobe/
├── ai.py             # prompt engine (topic -> Midjourney prompt)
├── api.py            # RapidAPI image-generation client
├── grid.py           # 2x2 grid -> four images
├── upscale.py        # RealESRGAN upscaling (lazy-loaded model)
├── upload.py         # Adobe Stock SFTP upload with dedupe cache
├── notifications.py  # optional webhook pings
├── config.py         # central config, reads all secrets from the environment
├── main.py           # orchestrates the whole pipeline
├── requirements.txt
├── .env.example
└── Real-ESRGAN-main.zip  # bundled reference copy of the upscaler source
```

---

## A note on responsible use

This tool automates *your* creative pipeline. Make sure the imagery you
generate and submit complies with Adobe Stock's contributor terms and the terms
of any generation API you use. Be a good citizen of the stock ecosystem.

## License

MIT — see [LICENSE](LICENSE).
