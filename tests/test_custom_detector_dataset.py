from scripts.prepare_detection_dataset import validate_dataset

def test_dataset_validator_checks_image_labels_and_class_ranges(tmp_path):
    for split in ('train','val'):
        (tmp_path/'images'/split).mkdir(parents=True)
        (tmp_path/'labels'/split).mkdir(parents=True)
        (tmp_path/'images'/split/'box.jpg').write_bytes(b'placeholder')
        (tmp_path/'labels'/split/'box.txt').write_text('0 0.5 0.5 0.2 0.3\n')
    counts=validate_dataset(tmp_path,['Box'])
    assert counts=={'train':{'images':1,'boxes':1},'val':{'images':1,'boxes':1}}
    (tmp_path/'labels'/'val'/'box.txt').write_text('2 0.5 0.5 0.2 0.3')
    try:validate_dataset(tmp_path,['Box'])
    except ValueError as exc:assert 'class ID out of range' in str(exc)
    else:raise AssertionError('Invalid class id was accepted')
