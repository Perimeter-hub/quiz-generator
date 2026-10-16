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

echo "▶ Step 1/5: Syncing files (local-first, never overwrites good local files)..."
if git rev-parse --git-dir >/dev/null 2>&1; then
    git pull --ff-only -q 2>/dev/null && echo "  ✓ git pull OK" || echo "  ℹ git pull skipped (local changes / no access) — using local files"
fi
mkdir -p "$QUIZ"
for f in batch_generation_queue.csv generate_images.py metadata.json; do
    if [ ! -s "${QUIZ}/${f}" ] || head -c 12 "${QUIZ}/${f}" | grep -q "404"; then
        curl -fsL "${REPO}/${QUIZ}/${f}?nocache=${TS}" -o "${QUIZ}/${f}" || { echo "  ✗ ${QUIZ}/${f} not found locally or on GitHub. Apply the quiz patch / git pull first."; exit 1; }
    fi
done
echo "  ✓ quiz files ready"
echo ""

echo "▶ Step 2/5: Checking shared scripts..."
for f in make_quiz_video.py generate_intro_card.py make_shorts.py prepare_review.py; do
    [ -s "shared/${f}" ] && ! head -c 12 "shared/${f}" | grep -q "404" || curl -fsL "${REPO}/shared/${f}?nocache=${TS}" -o "shared/${f}"
done
grep -q "\"$QUIZ\"" shared/generate_intro_card.py || { echo "  ✗ shared/generate_intro_card.py has no config for $QUIZ — run git pull / apply patch."; exit 1; }
echo "  ✓ OK"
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
echo "  Files: ${QUIZ}_final.mp4, ${QUIZ}_short.mp4, review.txt"
echo "  Take a look at the video, then run the ONLY command left:"
echo ""
echo "      bash shared/publish_quiz.sh $QUIZ"
echo ""
echo "  (uploads both videos as SCHEDULED — private until the next free slot)"
echo "════════════════════════════════════════"
