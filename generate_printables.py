#!/usr/bin/env python3

import html
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent
OUTPUTS = {
    "portrait": ROOT / "printable",
    "landscape": ROOT / "printable-landscape",
}


def inline_markdown(value: str) -> str:
    parts = re.split(r"(\*\*.*?\*\*|`.*?`)", value)
    rendered = []
    for part in parts:
        if part.startswith("**") and part.endswith("**"):
            rendered.append(f"<strong>{html.escape(part[2:-2])}</strong>")
        elif part.startswith("`") and part.endswith("`"):
            rendered.append(f"<code>{html.escape(part[1:-1])}</code>")
        else:
            rendered.append(html.escape(part))
    return "".join(rendered)


def parse_exercise(path: Path) -> tuple[str, str, list[str]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    title = next(line.removeprefix("# ").strip() for line in lines if line.startswith("# "))

    introduction_lines = []
    tasks = []
    index = 1
    while index < len(lines) and not re.match(r"\d+\. ", lines[index]):
        if lines[index].startswith("## "):
            break
        if lines[index].strip() and not lines[index].startswith("# "):
            introduction_lines.append(lines[index].strip())
        index += 1

    while index < len(lines) and not lines[index].startswith("## "):
        match = re.match(r"\d+\. (.*)", lines[index])
        if match:
            tasks.append(match.group(1).strip())
        elif lines[index].strip() and tasks:
            tasks[-1] += f" {lines[index].strip()}"
        index += 1

    if len(tasks) != 3:
        raise ValueError(f"{path.name} must contain exactly three numbered tasks")

    return title, " ".join(introduction_lines), tasks


def render_html(
    title: str, introduction: str, tasks: list[str], orientation: str = "portrait"
) -> str:
    task_items = "\n".join(f"<li>{inline_markdown(task)}</li>" for task in tasks)
    if orientation == "landscape":
        page_size = "A4 landscape"
        page_width, page_height = "297mm", "210mm"
        page_padding = "10mm 16mm"
        title_margin = "7mm"
        intro_margin = "6mm"
        task_margin = "4mm"
    else:
        page_size = "A4 portrait"
        page_width, page_height = "210mm", "297mm"
        page_padding = "16mm 18mm"
        title_margin = "11mm"
        intro_margin = "9mm"
        task_margin = "7mm"

    return f"""<!doctype html>
<html lang="da">
<head>
  <meta charset="utf-8">
  <title>{html.escape(title)}</title>
  <style>
    @page {{
      size: {page_size};
      margin: 0;
    }}
    * {{
      box-sizing: border-box;
    }}
    html, body {{
      width: {page_width};
      height: {page_height};
      margin: 0;
      padding: 0;
      background: white;
      color: #111;
      font-family: Arial, Helvetica, sans-serif;
    }}
    main {{
      width: {page_width};
      height: {page_height};
      padding: {page_padding};
      overflow: hidden;
    }}
    h1 {{
      margin: 0 0 {title_margin};
      border-bottom: 1.5mm solid #111;
      padding-bottom: 5mm;
      font-size: 32pt;
      line-height: 1.08;
    }}
    p {{
      margin: 0 0 {intro_margin};
      font-size: 25pt;
      line-height: 1.25;
    }}
    ol {{
      margin: 0;
      padding-left: 14mm;
      font-size: 25pt;
      line-height: 1.28;
    }}
    li {{
      margin: 0 0 {task_margin};
      padding-left: 2mm;
      break-inside: avoid;
    }}
    li::marker {{
      font-weight: 700;
    }}
    strong {{
      font-weight: 700;
    }}
    code {{
      font-family: "DejaVu Sans Mono", Consolas, monospace;
      font-size: 0.92em;
    }}
  </style>
</head>
<body>
  <main>
    <h1>{inline_markdown(title)}</h1>
    <p>{inline_markdown(introduction)}</p>
    <ol>
      {task_items}
    </ol>
  </main>
</body>
</html>
"""


def find_chrome() -> str:
    for command in ("google-chrome", "chromium", "chromium-browser"):
        executable = shutil.which(command)
        if executable:
            return executable
    raise RuntimeError("Chrome or Chromium is required to generate the PDFs")


def main() -> None:
    exercises = sorted(ROOT.glob("opgave-*.md"))
    if not exercises:
        raise RuntimeError("No exercise Markdown files were found")

    for output_dir in OUTPUTS.values():
        output_dir.mkdir(exist_ok=True)
    chrome = find_chrome()

    with tempfile.TemporaryDirectory(prefix="exercise-printables-") as temporary_dir:
        temporary_path = Path(temporary_dir)
        for source in exercises:
            title, introduction, tasks = parse_exercise(source)
            for orientation, output_dir in OUTPUTS.items():
                html_path = temporary_path / f"{source.stem}-{orientation}.html"
                pdf_path = output_dir / f"{source.stem}.pdf"
                html_path.write_text(
                    render_html(title, introduction, tasks, orientation),
                    encoding="utf-8",
                )

                subprocess.run(
                    [
                        chrome,
                        "--headless",
                        "--no-sandbox",
                        "--disable-gpu",
                        "--no-pdf-header-footer",
                        f"--print-to-pdf={pdf_path}",
                        html_path.as_uri(),
                    ],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                print(f"Created {pdf_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
