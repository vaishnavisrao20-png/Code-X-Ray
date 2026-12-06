"""main.py - Code X-Ray: analyze Python files and generate reports."""
import argparse
import logging
import os
import webbrowser
from pathlib import Path

from analyzer import analyze_file, scan_folder
from report import save_html, save_json, save_text

OUTPUT_DIR = "output"


def main():
    parser = argparse.ArgumentParser(description="Code X-Ray - Python code analyzer")
    parser.add_argument("path", nargs="?", default="sample_code",
                        help="a .py file or a folder (default: sample_code)")
    args = parser.parse_args()

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    logging.basicConfig(
        filename=os.path.join(OUTPUT_DIR, "xray.log"),
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
    )

    logging.info("Started scan of: %s", args.path)

    if os.path.isfile(args.path):
        results = [analyze_file(args.path)]
    elif os.path.isdir(args.path):
        results = scan_folder(args.path)
    else:
        print(f"❌ Path not found: {args.path}")
        logging.error("Path not found: %s", args.path)
        return

    if not results:
        print("No Python files found.")
        logging.warning("No .py files found in %s", args.path)
        return

    json_path = os.path.join(OUTPUT_DIR, "analysis.json")
    txt_path = os.path.join(OUTPUT_DIR, "summary.txt")
    html_path = os.path.join(OUTPUT_DIR, "report.html")

    save_json(results, json_path)
    save_text(results, txt_path)
    save_html(results, html_path)

    for r in results:
        if "error" in r:
            logging.error("%s -> %s", r["file"], r["error"])
            print(f"❌ {r['file']}: {r['error']}")
        else:
            logging.info("Analyzed %s (health %s)", r["file"], r["health_score"])
            print(f"✅ {r['file']}  health: {r['health_score']}/100  "
                  f"warnings: {len(r['warnings'])}")

    print(f"\nReports saved in the '{OUTPUT_DIR}' folder.")
    webbrowser.open(Path(html_path).resolve().as_uri())


if __name__ == "__main__":
    main()