#!/bin/bash
# Quiz Blitz — Step 2: upload main video + Short to YouTube as SCHEDULED (private until slot).
# Nothing goes public until the slot — you can still review/edit in Studio.
# Usage: bash shared/publish_quiz.sh quiz26            (next free slot from schedule)
#        bash shared/publish_quiz.sh quiz26 --at 2026-10-19T15:00:00-07:00
set -e
QUIZ="$1"; [ -z "$QUIZ" ] && { echo "Usage: bash shared/publish_quiz.sh <quizN> [--at ISO]"; exit 1; }
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
[ -f shared/client_secret.json ] || { echo "⚠ shared/client_secret.json missing — set up YouTube API first."; exit 1; }
if [ "$2" = "--at" ]; then AT="$3"; else AT=$(python3 shared/next_slot.py); fi
SHORT_AT=$(python3 shared/next_slot.py --short "$AT")
echo "Main video: $AT (LA)   Short: $SHORT_AT (LA)"
cd "$QUIZ"
rm -f published.json
python3 ../shared/upload_to_youtube.py --publish-at "$AT"
python3 ../shared/upload_to_youtube.py --short --publish-at "$SHORT_AT"
python3 ../shared/next_slot.py --reserve "$AT"
VID=$(python3 -c "import json;print(json.load(open('published.json'))['video_id'])")
SID=$(python3 -c "import json;print(json.load(open('published.json'))['short_id'])")
python3 - <<PY | pbcopy 2>/dev/null || true
import json;print(json.load(open('metadata.json'))['pinned_comment'])
PY
open "https://studio.youtube.com/video/$VID/comments" 2>/dev/null || true
open "https://studio.youtube.com/video/$SID/edit" 2>/dev/null || true
cd "$ROOT"; git add -A shared/schedule.json "$QUIZ" 2>/dev/null; git commit -qm "Published $QUIZ ($AT)" 2>/dev/null || true
echo ""
echo "════════════════════════════════════════"
echo "  ✅ SCHEDULED — $QUIZ"
echo "  Main:  https://youtu.be/$VID  ($AT)"
echo "  Short: https://youtu.be/$SID  ($SHORT_AT, description already links the main video)"
echo "  Thumbnail, playlist, comment: done automatically."
echo "  ONLY 2 CLICKS LEFT in Studio (the API cannot do them; pages are already open):"
echo "    1. Comments tab → ⋮ on our comment → Pin   (text is in your clipboard if the comment is missing)"
echo "    2. Short → Details → Related video → pick the main video"
echo "  Then save to GitHub:  git push"
echo "════════════════════════════════════════"
