#!/bin/bash
# Quiz Blitz — One-Command Build & Review
# Downloads quiz files + shared scripts from GitHub, builds video+intro+short,
# then prepares a review package (title/description/tags/pinned comment) for
# YOU to check and publish manually on YouTube. Does NOT auto-upload.
#
# Usage:  bash shared/deploy_quiz.sh quiz18
#
set -e

if [ -z "$1" ]; then
    echo "Usage: bash shared/deploy_quiz.sh <quizN>"
    echo "Example: bash shared/deploy_quiz.sh quiz18"
    exit 1
fi

QUIZ="$1"
REPO="https://raw.githubusercontent.com/Perimeter-hub/quiz-generator/main"
TS=$(date +%s)

echo "════════════════════════════════════════"
echo "  Quiz Blitz — Build & Review"
echo "  Target: $QUIZ"
echo "════════════════════════════════════════"
echo ""

echo "▶ Step 1/5: Downloading quiz files from GitHub..."
mkdir -p "$QUIZ"
for f in batch_generation_queue.csv generate_images.py metadata.json; do
    curl -sL "${REPO}/${QUIZ}/${f}?nocache=${TS}" -o "${QUIZ}/${f}"
done
echo "  ✓ CSV, generator, metadata downloaded"
echo ""

echo "▶ Step 2/5: Downloading latest shared scripts..."
for f in make_quiz_video.py generate_intro_card.py make_shorts.py prepare_review.py; do
    curl -sL "${REPO}/shared/${f}?nocache=${TS}" -o "shared/${f}"
done
echo "  ✓ All scripts updated"
echo ""

cd "$QUIZ"

echo "▶ Step 3/5: Generating images (skips if already present)..."
if [ ! -d "images_and_videos" ] || [ -z "$(ls -A images_and_videos 2>/dev/null)" ]; then
    python3 generate_images.py
else
    echo "  Images already present — skipping"
fi
echo ""

echo "▶ Step 4/5: Assembling video (music auto-copied from quiz1/), intro card, Short..."
python3 ../shared/make_quiz_video.py
python3 ../shared/generate_intro_card.py
python3 ../shared/make_shorts.py
echo ""

echo "▶ Step 5/5: Preparing review package..."
python3 ../shared/prepare_review.py

echo ""
echo "════════════════════════════════════════"
echo "  ✅ READY FOR YOUR REVIEW — $QUIZ"
echo "════════════════════════════════════════"
echo "  Files ready to upload:"
echo "    ${QUIZ}_final.mp4"
echo "    ${QUIZ}_short.mp4"
echo "  Full details: ${QUIZ}/review.txt"
echo "  Nothing was uploaded automatically — publish manually when happy."
echo "════════════════════════════════════════"
