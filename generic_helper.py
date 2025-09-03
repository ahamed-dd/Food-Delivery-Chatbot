import re

def extract_session(text):
    match = re.search(r"/sessions/(.*?)contexts/", text)
    if match:
        extracted_string = match.group(1)
        return extracted_string
    return ""

def convert_to_string(food_dict):
    order_text = ", ".join(
    f"{int(qty)} {item}{'s' if qty > 1 else ''}" 
    for item, qty in food_dict.items()
)
    return order_text