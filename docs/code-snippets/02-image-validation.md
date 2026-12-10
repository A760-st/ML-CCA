# 2. Image validation

**Source:** [`ai/image_processor.py`](../../ai/image_processor.py), function `read_image` (lines 5–9).

```python
def read_image(data):
    if len(data)>MAX_IMAGE_BYTES:raise ValueError('Image exceeds the 10 MB limit.')
    try:
        im=Image.open(BytesIO(data)); im.verify(); im=Image.open(BytesIO(data)).convert('RGB'); return im
    except (UnidentifiedImageError,OSError) as exc:raise ValueError('The upload is not a valid image.') from exc
```

**Role:** Reject oversized or malformed user uploads before inference and normalize accepted images to RGB. The configured input limit is 10 MB.
