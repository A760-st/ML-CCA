# SKU-110K sample evaluation

The existing **AI Product Detection** page contains the dataset loader and evaluation results. No route or navigation item was added. The Load Sample Dataset button downloads up to 64 individual images and annotations from the authors' validation split via a public dataset viewer API; it does not download the 13.6 GB archive. The local subset is stored in `data/sku110k/` and is excluded from Git. Each selected image is checked for decodeability and dimensions, and each image has a sidecar JSON containing the original single-class bounding boxes as absolute-pixel COCO `[x, y, width, height]` values.

SKU-110K is provided for academic and non-commercial use; attribution is required. Cite Eran Goldman et al., “Precise Detection in Densely Packed Scenes,” CVPR 2019. See the [authors' repository](https://github.com/eg4000/SKU110K_CVPR19) and [FineDetection's converted mirror/source card](https://huggingface.co/datasets/finedet/sku110k). Do not use the downloaded subset or resulting artifacts for commercial use without separate permission from the rights holders.

## Evaluation protocol

The existing checkpoint is evaluated without fine-tuning. Since SKU-110K has a single generic `object` class and the pretrained COCO detector has unrelated categories, the evaluation is explicitly **class-agnostic**: predicted categories are ignored, and each predicted box is scored as an `object`. This measures generic localization on densely packed retail shelves; it does not measure per-SKU recognition.

- Inference runs on CPU with batch size 1, 640-pixel inference size, confidence floor 0.001, class-agnostic NMS, and maximum 1,000 predictions per image.
- Precision, recall and F1 use confidence ≥0.25 and one-to-one greedy IoU matching at IoU ≥0.50.
- AP sorts all predictions globally by confidence, uses one-to-one matching per image at each IoU threshold, and computes 101-point interpolated AP.
- mAP@0.5 is AP at IoU 0.50. mAP@0.5:0.95 is the mean AP over 0.50, 0.55, …, 0.95.
- Inference time is measured around each CPU `model.predict` call and averaged per image; dataset decode and metric computation are not included.

The evaluation runs in a background worker and updates the progress indicator in the same page. Results, date, checkpoint, protocol and aggregate counts are written to `data/sku110k/evaluation_results.json`. Re-run evaluation after changing the selected checkpoint. A custom warehouse detector is optional; the default COCO checkpoint can be evaluated directly.

## Verified local run (2026-12-07)

Loaded **64** genuine validation images (**9,593** object annotations, approximately **74 MB**) and evaluated the existing local `models/yolov8n.pt` on CPU.

| Metric | Result |
|---|---:|
| Precision @ confidence 0.25, IoU 0.50 | 86.76% |
| Recall @ confidence 0.25, IoU 0.50 | 3.83% |
| F1 @ confidence 0.25, IoU 0.50 | 7.33% |
| mAP@0.5 | 28.02% |
| mAP@0.5:0.95 | 12.28% |
| Average CPU inference | 649.2 ms/image |

These are measured outputs of this checkpoint and subset under the protocol above; the low recall is preserved and not hidden. The subset is an evaluation sample, not a training split. No weights were fine-tuned.
