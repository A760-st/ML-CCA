from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import re
import shutil
import tempfile

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "documentation-package" / "SmartFulfillAI_Documentation.zip"

with tempfile.TemporaryDirectory(prefix="sfai-doc-package-") as temporary:
    stage = Path(temporary) / "SmartFulfillAI_Documentation"
    stage.mkdir()
    (stage / "screenshots").mkdir()
    (stage / "code-snippets").mkdir()
    (stage / "supporting").mkdir()

    (stage / "README.md").write_text(
        "# SmartFulfill AI Documentation\n\n"
        "Professional technical documentation for the existing SmartFulfill AI academic warehouse automation prototype. "
        "This package includes an architecture diagram, engineering and AI notes, a verification record, eight source-derived snippets and genuine screenshots.\n\n"
        "The screenshots and this package describe a local Streamlit application run. The root repository README contains setup instructions and links to the separate Streamlit deployment and isolated 3D demo. "
        "This project is not an Amazon system and does not control physical robots.\n\n"
        "Start with [DOCUMENTATION_INDEX.md](DOCUMENTATION_INDEX.md). All image and documentation links are relative to this folder.\n",
        encoding="utf-8",
    )
    shutil.copy2(ROOT / "documentation-package" / "DOCUMENTATION_INDEX.md", stage / "DOCUMENTATION_INDEX.md")

    for name in [
        "PROJECT_OVERVIEW.md",
        "ARCHITECTURE.md",
        "ENGINEERING_DECISIONS.md",
        "AI_ML_IMPLEMENTATION.md",
        "TESTING_AND_VERIFICATION.md",
    ]:
        text = (ROOT / "docs" / name).read_text(encoding="utf-8")
        text = text.replace(
            "[`sku110k_evaluation.md`](sku110k_evaluation.md)",
            "[`supporting/sku110k_evaluation.md`](supporting/sku110k_evaluation.md)",
        )
        text = text.replace(
            "See [architecture](ARCHITECTURE.md), [AI/ML](AI_ML_IMPLEMENTATION.md), [engineering decisions](ENGINEERING_DECISIONS.md), [verification](TESTING_AND_VERIFICATION.md), and [the existing README](../README.md).",
            "See [architecture](ARCHITECTURE.md), [AI/ML](AI_ML_IMPLEMENTATION.md), [engineering decisions](ENGINEERING_DECISIONS.md), and [verification](TESTING_AND_VERIFICATION.md). Repository setup instructions are in the root README outside this ZIP.",
        )
        (stage / name).write_text(text, encoding="utf-8")

    snippet_dir = ROOT / "docs" / "code-snippets"
    for file in snippet_dir.glob("*.md"):
        text = file.read_text(encoding="utf-8")
        text = re.sub(
            r"\[`([^`]+)`\]\((?:\.\./)+([^\)]+)\)",
            lambda match: f"`{match.group(2)}`",
            text,
        )
        (stage / "code-snippets" / file.name).write_text(text, encoding="utf-8")

    screenshot_names = [
        "dashboard.png",
        "inventory-management.png",
        "product-management.png",
        "order-fulfilment.png",
        "yolo-object-detection.png",
        "yolo-object-detection-detail.png",
        "ai-dataset-evaluation.png",
        "ai-product-detection-page.png",
        "robot-route-optimisation.png",
        "multi-robot-coordination.png",
        "robot-twin-live-map.png",
        "analytics-dashboard.png",
        "robot-simulation.png",
        "about-project.png",
        "smartfulfill-3d-overview.png",
        "smartfulfill-3d-warehouse.png",
        "smartfulfill-3d-operations.png",
        "smartfulfill-3d-existing-screens.png",
    ]
    for name in screenshot_names:
        shutil.copy2(ROOT / "docs" / "screenshots" / name, stage / "screenshots" / name)

    supporting = [
        "docs/sku110k_evaluation.md",
        "docs/ai_ml_methodology.md",
        "docs/warehouse_simulation.md",
        "reports/baseline_vs_optimized_experiment.md",
        "INTEGRATION_TEST_REPORT.md",
        "MULTI_ROBOT_TEST_REPORT.md",
    ]
    for relative in supporting:
        shutil.copy2(ROOT / relative, stage / "supporting" / Path(relative).name)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(OUTPUT, "w", ZIP_DEFLATED, compresslevel=7) as archive:
        for file in stage.rglob("*"):
            if file.is_file():
                archive.write(file, Path("SmartFulfillAI_Documentation") / file.relative_to(stage))

with ZipFile(OUTPUT) as archive:
    bad_member = archive.testzip()
    names = archive.namelist()
    assert bad_member is None, bad_member
    assert "SmartFulfillAI_Documentation/ARCHITECTURE.md" in names
    assert sum("/code-snippets/0" in name and name.endswith(".md") for name in names) == 8
    assert sum("/screenshots/" in name and name.endswith(".png") for name in names) == 18
    forbidden = [
        name for name in names
        if any(marker in name.lower() for marker in ("node_modules", ".venv", "smartfulfill.db", ".pt", ".env", "__pycache__"))
    ]
    assert not forbidden, forbidden
    print(f"ZIP: {OUTPUT.resolve()}")
    print(f"Files: {len(names)}")
    print(f"Bytes: {OUTPUT.stat().st_size}")
    print(f"CRC: {bad_member or 'OK'}")
