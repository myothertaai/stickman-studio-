#!/usr/bin/env bash
# One-time setup. Runs automatically when the Codespace is created.
set -e
cd "$(dirname "$0")"
echo ""
echo "🛠️  Setting up Stickman Zombie Studio (first time takes a few minutes)..."

SUDO=""
if [ "$(id -u)" != "0" ] && command -v sudo >/dev/null 2>&1; then SUDO="sudo"; fi
if ! command -v ffmpeg >/dev/null 2>&1 || ! fc-list 2>/dev/null | grep -qi dejavu; then
  echo "📦 Installing video tools (ffmpeg, fonts)..."
  $SUDO apt-get update -y -qq
  $SUDO apt-get install -y -qq ffmpeg fonts-dejavu-core >/dev/null
fi

echo "🐍 Installing Python packages..."
python3 -m pip install --quiet --upgrade pip
python3 -m pip install --quiet -r requirements.txt

echo "🎙️  Downloading the free Kokoro voice model (~350 MB)..."
mkdir -p models
BASE="https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"
for f in kokoro-v1.0.onnx voices-v1.0.bin; do
  if [ ! -s "models/$f" ]; then
    curl -fL --retry 3 -o "models/$f.part" "$BASE/$f" && mv "models/$f.part" "models/$f"
  fi
done

if ! command -v opencode >/dev/null 2>&1; then
  echo "🤖 Installing OpenCode (free AI agent)..."
  npm install -g opencode-ai >/dev/null 2>&1 || curl -fsSL https://opencode.ai/install | bash
fi

python3 studio/make.py catalog >/dev/null
echo ""
echo "✅ Stickman Studio is ready!"
echo "   Type:  opencode"
echo "   Then:  Make a 10-minute stickman zombie episode about being trapped in a subway"
echo ""
