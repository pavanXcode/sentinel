"""
Shared YOLOv8 training utilities for all detection modules.
Run from PC with GPU; export weights to Raspberry Pi.
"""

from pathlib import Path
import argparse


def train_yolo(
    data_yaml: str,
    model: str = "yolov8n.pt",
    epochs: int = 100,
    imgsz: int = 640,
    batch: int = 16,
    project: str = "runs",
    name: str = "train",
    device: str = "0",
    patience: int = 20,
):
    from ultralytics import YOLO

    yolo = YOLO(model)
    results = yolo.train(
        data=data_yaml,
        epochs=epochs,
        imgsz=imgsz,
        batch=batch,
        project=project,
        name=name,
        device=device,
        patience=patience,
        plots=True,
        save=True,
    )
    return results


def export_for_pi(weights: str, format: str = "onnx", imgsz: int = 160):
    """Export for faster Pi inference (optional ONNX runtime)."""
    from ultralytics import YOLO

    model = YOLO(weights)
    return model.export(format=format, imgsz=imgsz, simplify=True)


def main():
    parser = argparse.ArgumentParser(description="Train YOLOv8 module")
    parser.add_argument("--data", required=True, help="Path to dataset.yaml")
    parser.add_argument("--model", default="yolov8n.pt")
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--device", default="0")
    parser.add_argument("--name", default="train")
    parser.add_argument("--export", action="store_true")
    args = parser.parse_args()

    train_yolo(
        data_yaml=args.data,
        model=args.model,
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        name=args.name,
        device=args.device,
    )

    if args.export:
        best = Path("runs") / args.name / "weights" / "best.pt"
        if best.exists():
            export_for_pi(str(best), imgsz=160)
            print(f"Exported from {best}")


if __name__ == "__main__":
    main()
