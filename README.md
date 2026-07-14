<div align="center">

# 🎨 Stock Studio

### An AI stock-image assembly line — topics in, upload-ready 16:9 PNGs out.

*You bring the ideas. The pipeline does the schlep.*

<br/>

![Stock Studio in action](docs/media/demo.gif)

<br/>

[![CI](https://github.com/waleedsworld/adobe/actions/workflows/tests.yml/badge.svg)](https://github.com/waleedsworld/adobe/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![Tests](https://img.shields.io/badge/tests-49%20passing-brightgreen)
![License](https://img.shields.io/badge/license-MIT-green)
![Keys required](https://img.shields.io/badge/offline%20demo-zero%20keys-informational)

**Live demo:** _deploying soon_ · **Offline demo:** works right now, no keys →  `stock-studio demo`

</div>

---

Feed it words like `architecture`, `water splash`, or `AI chatbot` and Stock
Studio will **write the prompts**, **generate the art**, **slice the grids**,
**sharpen everything with RealESRGAN**, **tag each asset with Adobe-ready
metadata**, and (if you ask nicely) **push the finished PNGs straight up your
Adobe Stock contributor SFTP**.

Quality in, quality out — but every boring step in between is now on autopilot.

---

## ✨ What's new in this release

The pipeline used to be a one-way batch script. This release turns it into a
proper *toolkit* — inspectable, testable, and pleasant to drive by hand.

| 🚀 Feature | What it gets you |
|-----------|------------------|
| **🅰️/🅱️ Prompt variants** | Two curated prompt personalities — `a` *cinematic photoreal* (16:9) and `b` *editorial minimal* (3:2). A/B your whole run with one flag or `PROMPT_VARIANT`. |
| **🏷️ Adobe Stock metadata engine** | Auto-generates an SEO title, up to **50 ordered keywords**, and the correct **category (1–21)** per asset — then embeds it into the PNG as **XMP** and exports the contributor **CSV**. No more rejected uploads. |
| **🩺 `doctor` preflight** | One command tells you exactly which keys, deps and writable dirs are ready — colour-coded, before you burn a single API credit. |
| **🖥️ Interactive TUI control room** | A `rich`-powered dashboard to preview prompts, pick variants, and watch the pipeline breathe. |
| **📦 Real CLI** | `pip install .` gives you a first-class `stock-studio` command with subcommands — no more hunting for the right `python foo.py`. |
| **🧩 Multiple output modes** | Prompts as plain text, `--json` (pipe it anywhere), verbose, or compact. |
| **⚡ Faster cold starts** | Heavy Torch imports are lazy-loaded, so the light path (prompting + metadata) starts instantly. |
| **✅ 49 tests + CI** | A full `pytest` suite and GitHub Actions workflow guard every step. |

---

## 🎬 See it move

### `stock-studio doctor` — know before you go

<div align="center">

![doctor preflight](docs/media/frames/doctor.png)

</div>

### 🅰️ vs 🅱️ — same topic, two moods

<div align="center">

![prompt variants](docs/media/frames/variants.png)

</div>

> Variant **A** leans *serene / studio-lit / 16:9*. Variant **B** leans
> *understated / editorial / 3:2*. Flip the whole pipeline with
> `PROMPT_VARIANT=b python main.py`, or per-call with `ai("cars", "b")`.

### 🏷️ Metadata that Adobe Stock actually reads

<div align="center">

![metadata engine](docs/media/frames/metadata.png)

</div>

---

## 🧭 How the assembly line works

```
topics ─▶ ai ─▶ api ─▶ grid ─▶ upscale ─▶ metadata ─▶ upload
         prompt  gen    slice   sharpen    tag+CSV     SFTP
```

1. **Prompting** (`ai.py`) — each topic becomes a rich, generation-ready
   Midjourney prompt (mood + photographic style + aspect params). Works offline
   with a built-in template engine; opt into a real LLM if you'd rather. **New:**
   A/B variants and JSON/plain/verbose/compact output modes.
2. **Generation** (`api.py`) — submits every prompt to the RapidAPI *Midjourney
   experience* endpoint, collects task ids, then polls for finished grid URLs.
3. **Slicing** (`grid.py`) — downloads each 2×2 grid and chops it into four
   standalone images, keeping a dated backup of every quadrant.
4. **Upscaling** (`upscale.py`) — runs each image through RealESRGAN (×2/×4/×8)
   and crops to a clean 16:9. **New:** heavy imports are deferred for fast startup.
5. **Metadata** (`metadata.py`) — writes the title, ordered keyword set and Adobe
   Stock category, embeds them as XMP, and exports the contributor CSV.
6. **Delivery** (`upload.py`) — uploads results to your Adobe Stock contributor
   SFTP, with a local cache so nothing gets sent twice.
7. **Pings** (`notifications.py`) — optional webhook shouts so you don't have to
   babysit the terminal.

The whole thing is stitched together by `main.py` — or drive any step by hand
with the `stock-studio` CLI.

---

## 🚀 Quick start (copy-paste friendly)

```bash
# 1. Clone
git clone https://github.com/waleedsworld/adobe.git
cd adobe

# 2. Create and activate a virtual environment
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

# 3a. Light path — prompting + metadata, zero heavy deps, no keys
pip install requests Pillow python-dotenv
pip install -e .                  # exposes the `stock-studio` command

# 3b. …or the full pipeline (adds Torch + RealESRGAN, ~2 GB)
pip install -r requirements.txt
```

### 👋 Try it with zero keys

```bash
stock-studio demo                       # sample prompts, offline
stock-studio doctor                     # what's configured, what's missing
stock-studio prompt "water splash" --variant b
stock-studio metadata --show "architecture"
```

Everything above runs **without a single API key**. When you're ready for real
imagery, fill in `.env` and run the pipeline.

### 🔑 Going live

```bash
cp .env.example .env                    # then fill in your keys
stock-studio doctor                     # confirm it's all green
stock-studio run                        # generate → slice → upscale
stock-studio upload                     # push results/ to Adobe Stock
```

Nothing sensitive lives in the code — every credential is read from your `.env`
(see `config.py`).

---

## 🛠️ The `stock-studio` command

| Command | Does |
|---------|------|
| `stock-studio demo` | Print sample prompts offline (no keys). |
| `stock-studio prompt <topic…> [--variant a\|b]` | Build generation-ready prompt(s). |
| `stock-studio doctor` | Preflight: keys, deps, writable dirs. |
| `stock-studio metadata …` | Titles / keywords / category / CSV / XMP. |
| `stock-studio tui` | Launch the interactive control room (needs `rich`). |
| `stock-studio run` | Run the full pipeline (needs `RAPIDAPI_KEY`). |
| `stock-studio upload` | Push `results/` to Adobe Stock over SFTP. |

Prefer scripts? Every subcommand maps onto a plain module you can still call
directly (`python ai.py …`, `python metadata.py …`, `python doctor.py`).

---

## 📂 Where things land

| Folder | Contents |
|--------|----------|
| `output/` | Freshly sliced grid quadrants. |
| `results/` | Upscaled, 16:9, upload-ready PNGs (with embedded XMP). |
| `bk/<date>/` | Dated quadrant backups — nothing is ever silently lost. |
| `weights/` | RealESRGAN model weights (downloaded on first upscale). |

---

## 🧪 Tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

49 tests cover prompting, the API client, grid-slicing, config, notifications,
upload, robustness, and an end-to-end smoke of the pipeline. CI runs them on
every push.

---

## ⚠️ Fair warning

This is a personal automation toolkit. Generating stock imagery at scale is only
as good as the topics and taste you give it. Use it responsibly, respect the
generation API's rate limits, and only upload work you're proud to put your name
on.

---

## 📄 License

[MIT](LICENSE) — go make something worth licensing.
