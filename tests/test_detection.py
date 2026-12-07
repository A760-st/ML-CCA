import pytest
from ai.image_processor import read_image
from ai.product_classifier import map_category

def test_invalid_image_rejected():
    with pytest.raises(ValueError):read_image(b'not an image')

def test_class_mapping_is_conservative():
    assert map_category('bottle')=='Bottles'
    assert map_category('toaster')=='Unknown'
