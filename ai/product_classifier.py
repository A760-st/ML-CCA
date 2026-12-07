# Deliberately narrow mapping: COCO classes do not uniquely identify most SKU-level goods.
COCO_TO_CATEGORY={'bottle':'Bottles','cup':'Household','laptop':'Electronics','cell phone':'Electronics','handbag':'Accessories','backpack':'Accessories','suitcase':'Accessories','shoe':'Footwear'}
def map_category(class_name):return COCO_TO_CATEGORY.get(str(class_name).lower(),'Unknown')
