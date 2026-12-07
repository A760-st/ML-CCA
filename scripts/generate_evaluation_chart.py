"""Generate a static SVG from the saved real SKU-110K evaluation result."""
from __future__ import annotations

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULT = ROOT / 'data' / 'sku110k' / 'evaluation_results.json'
OUTPUT = ROOT / 'reports' / 'charts' / 'sku110k-evaluation.svg'


def generate(source=RESULT, target=OUTPUT):
    result = json.loads(Path(source).read_text(encoding='utf-8'))
    metrics = [
        ('Precision', result['precision']),
        ('Recall', result['recall']),
        ('F1-score', result['f1']),
        ('mAP@0.5', result['map50']),
        ('mAP@0.5:0.95', result['map50_95']),
    ]
    width, height = 1080, 470
    left, top, plot_width, plot_height = 90, 96, 920, 260
    bar_width, gap = 108, 68
    x_starts = [left + 25 + i * (bar_width + gap) for i in range(len(metrics))]
    palette = ['#2563eb', '#ea580c', '#7c3aed', '#059669', '#0f766e']
    elements = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" rx="16" fill="#ffffff"/>',
        '<text x="48" y="42" font-family="Segoe UI,Arial,sans-serif" font-size="24" font-weight="700" fill="#14253a">SKU-110K class-agnostic evaluation</text>',
        '<text x="48" y="68" font-family="Segoe UI,Arial,sans-serif" font-size="13" fill="#52657a">Measured CPU results · one generic object class · IoU-based box matching</text>',
    ]
    for tick in (0, 25, 50, 75, 100):
        y = top + plot_height * (1 - tick / 100)
        elements.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left + plot_width}" y2="{y:.1f}" stroke="#e5ebf2"/>')
        elements.append(f'<text x="{left - 14}" y="{y + 4:.1f}" text-anchor="end" font-family="Segoe UI,Arial,sans-serif" font-size="12" fill="#6b7c90">{tick}%</text>')
    for (label, value), x, color in zip(metrics, x_starts, palette):
        pct = value * 100
        bar_h = plot_height * value
        y = top + plot_height - bar_h
        elements.append(f'<rect x="{x}" y="{y:.1f}" width="{bar_width}" height="{bar_h:.1f}" rx="7" fill="{color}"/>')
        elements.append(f'<text x="{x + bar_width / 2}" y="{max(top - 4, y - 10):.1f}" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" font-size="14" font-weight="700" fill="#24374b">{pct:.2f}%</text>')
        elements.append(f'<text x="{x + bar_width / 2}" y="{top + plot_height + 24}" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" font-size="13" fill="#35495e">{html.escape(label)}</text>')
    checkpoint = html.escape(Path(result['model_checkpoint']).name)
    meta = f"{result['evaluated_image_count']} validation images · {result['annotation_count']:,} boxes · {result['inference_ms_per_image']:.1f} ms/image · {checkpoint} · {html.escape(result['evaluated_at'])}"
    elements.extend([
        f'<text x="48" y="426" font-family="Segoe UI,Arial,sans-serif" font-size="12" fill="#52657a">{meta}</text>',
        '<text x="48" y="449" font-family="Segoe UI,Arial,sans-serif" font-size="11" fill="#7a8796">Precision/recall/F1 use confidence ≥0.25; AP uses confidence ≥0.001. This chart measures generic localization, not SKU identity.</text>',
        '</svg>',
    ])
    Path(target).parent.mkdir(parents=True, exist_ok=True)
    Path(target).write_text('\n'.join(elements), encoding='utf-8')
    return Path(target)


if __name__ == '__main__':
    print(generate())
