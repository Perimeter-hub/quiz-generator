#!/usr/bin/env python3
"""
Quiz Blitz — Review Package Generator
Reads metadata.json and prints a clean, copy-paste-ready summary of everything
needed to publish the quiz manually on YouTube: title, description, tags,
pinned comment — for both the main video and the Short.
Also writes review.txt into the quiz folder for convenience.

Usage: run from inside a quiz folder (after build_quiz.sh / deploy_quiz.sh)
  python3 ../shared/prepare_review.py
"""
import json, os, sys

def load_metadata():
    if not os.path.exists("metadata.json"):
        print("ERROR: metadata.json not found in this folder.")
        sys.exit(1)
    with open("metadata.json", encoding="utf-8") as f:
        return json.load(f)


def section(title):
    line = "=" * 60
    print(f"\n{line}\n  {title}\n{line}")


def main():
    meta = load_metadata()
    folder = os.path.basename(os.path.abspath("."))
    v = meta.get("video", {})
    s = meta.get("short", {})
    pinned = meta.get("pinned_comment", "")

    out_lines = []
    def emit(text=""):
        print(text)
        out_lines.append(text)

    emit("")
    emit("#" * 60)
    emit(f"#  READY FOR REVIEW — {folder}")
    emit("#" * 60)

    emit("\n--- MAIN VIDEO ---")
    emit(f"File: {folder}_final.mp4")
    emit(f"\nTitle:\n{v.get('title','')}")
    emit(f"\nDescription:\n{v.get('description','')}")
    emit(f"\nTags:\n{', '.join(v.get('tags', []))}")
    emit(f"\nCategory ID: {v.get('category_id','')}")
    emit(f"Language: {v.get('language','en')}")

    emit("\n--- SHORT ---")
    emit(f"File: {folder}_short.mp4")
    emit(f"\nTitle:\n{s.get('title','')}")
    emit(f"\nDescription:\n{s.get('description','')}")
    emit(f"\nTags:\n{', '.join(s.get('tags', []))}")

    emit("\n--- PINNED COMMENT (post after upload, then pin) ---")
    emit(pinned)

    emit("\n--- MANUAL STEPS ---")
    emit("1. Go to studio.youtube.com -> Create -> Upload video")
    emit(f"2. Upload {folder}_final.mp4, paste Title/Description/Tags above")
    emit("3. Set thumbnail: images_and_videos/intro_card.png (or let YouTube use first frame)")
    emit("4. Set Language = English (US) in Advanced settings")
    emit("5. Publish (or schedule)")
    emit(f"6. Upload {folder}_short.mp4 the same way, 30-60 min later")
    emit("7. Post the pinned comment above, then pin it (3-dot menu -> Pin)")
    emit("8. On the Short: Add similar video -> link to the main video")
    emit("#" * 60)

    with open("review.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(out_lines))
    print(f"\n(Also saved to {folder}/review.txt)")


if __name__ == "__main__":
    main()
