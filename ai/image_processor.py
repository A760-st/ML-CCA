from io import BytesIO
from PIL import Image,UnidentifiedImageError
from config import MAX_IMAGE_BYTES

def read_image(data):
    if len(data)>MAX_IMAGE_BYTES:raise ValueError('Image exceeds the 10 MB limit.')
    try:
        im=Image.open(BytesIO(data)); im.verify(); im=Image.open(BytesIO(data)).convert('RGB'); return im
    except (UnidentifiedImageError,OSError) as exc:raise ValueError('The upload is not a valid image.') from exc
