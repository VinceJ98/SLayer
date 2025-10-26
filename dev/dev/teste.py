def change_brightness(hex_color, brightness_offset):
    rgb = [int(hex_color[i:i+2], 16) + brightness_offset for i in (1, 3, 5)]
    rgb = [min(255, max(0, value)) for value in rgb]  # Ensure values are between 0 and 255
    return '#' + ''.join(f'{value:02x}' for value in rgb)

print(change_brightness("#36719F",3))