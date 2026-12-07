#!/usr/bin/env python3
"""Create a label-count chart from a YOLO dataset YAML."""

import argparse
import html
from pathlib import Path

import yaml


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("data_yaml", type=Path)
    parser.add_argument("--output", type=Path, default=Path("docs/research-paper/figures/pothole_split_counts.svg"))
    args = parser.parse_args()
    config_path = args.data_yaml.resolve()
    config = yaml.safe_load(config_path.read_text())
    root = Path(config.get("path", config_path.parent))
    if not root.is_absolute():
        root = (config_path.parent / root).resolve()
    names = config["names"]
    if isinstance(names, dict):
        names = [names[index] for index in sorted(names)]
    splits = {}
    for split in ("train", "val", "test"):
        image_dir = Path(config[split])
        if not image_dir.is_absolute():
            image_dir = root / image_dir
        label_dir = Path(str(image_dir).replace("/images/", "/labels/"))
        counts = [0] * len(names)
        for label in label_dir.rglob("*.txt"):
            for line in label.read_text().splitlines():
                if not line.strip():
                    continue
                class_id = int(line.split()[0])
                counts[class_id] += 1
        splits[split.title()] = counts

    args.output.parent.mkdir(parents=True, exist_ok=True)
    width, height = 800, 470
    left, top, plot_width, plot_height = 90, 90, 670, 290
    max_value = max(max(values) for values in splits.values())
    max_axis = ((max_value + 99) // 100) * 100
    colors = ["#147d73", "#4c8dca", "#ed9c41", "#8c6bb1"]
    elements = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="400" y="42" text-anchor="middle" font-family="Arial,sans-serif" font-size="21" font-weight="600">Pothole annotations by supplied split</text>',
    ]
    for tick in range(0, max_axis + 1, max(1, max_axis // 4)):
        y = top + plot_height - tick / max_axis * plot_height
        elements.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left + plot_width}" y2="{y:.1f}" stroke="#d9e0e4"/>')
        elements.append(f'<text x="{left - 12}" y="{y + 4:.1f}" text-anchor="end" font-family="Arial,sans-serif" font-size="12" fill="#46515a">{tick}</text>')
    group_width = plot_width / len(splits)
    bar_width = min(72, group_width * 0.55 / max(1, len(names)))
    for split_index, (split, counts) in enumerate(splits.items()):
        center = left + group_width * (split_index + 0.5)
        total_bars_width = len(names) * bar_width
        for class_index, name in enumerate(names):
            value = counts[class_index]
            x = center - total_bars_width / 2 + class_index * bar_width
            bar_height = value / max_axis * plot_height
            y = top + plot_height - bar_height
            elements.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_width - 4:.1f}" height="{bar_height:.1f}" rx="4" fill="{colors[class_index % len(colors)]}"/>')
            elements.append(f'<text x="{x + (bar_width - 4) / 2:.1f}" y="{y - 7:.1f}" text-anchor="middle" font-family="Arial,sans-serif" font-size="13" fill="#263238">{value}</text>')
        elements.append(f'<text x="{center:.1f}" y="{top + plot_height + 28}" text-anchor="middle" font-family="Arial,sans-serif" font-size="14" fill="#263238">{html.escape(split)}</text>')
    elements.extend([
        f'<text x="22" y="{top + plot_height / 2}" transform="rotate(-90 22 {top + plot_height / 2})" text-anchor="middle" font-family="Arial,sans-serif" font-size="14" fill="#263238">Annotated bounding boxes</text>',
        '</svg>',
    ])
    args.output.write_text("\n".join(elements) + "\n")
    print(f"Wrote {args.output} with counts {splits}")


if __name__ == "__main__":
    main()
