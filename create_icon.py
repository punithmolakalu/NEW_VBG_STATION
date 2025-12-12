"""
Create icon file for the executable
This creates a simple icon using PIL/Pillow
"""

try:
    from PIL import Image, ImageDraw, ImageFont
    import os
    
    # Create a 256x256 icon
    size = 256
    img = Image.new('RGBA', (size, size), (45, 45, 45, 255))  # Dark background
    draw = ImageDraw.Draw(img)
    
    # Draw a laser beam icon (simplified)
    # Draw a circle for the laser
    center = size // 2
    radius = 80
    
    # Outer circle (laser housing)
    draw.ellipse(
        [center - radius, center - radius, center + radius, center + radius],
        fill=(68, 68, 255, 255),  # Blue
        outline=(255, 255, 255, 255),
        width=4
    )
    
    # Inner circle (laser beam)
    inner_radius = radius - 20
    draw.ellipse(
        [center - inner_radius, center - inner_radius, center + inner_radius, center + inner_radius],
        fill=(100, 150, 255, 255)  # Light blue
    )
    
    # Draw wavelength lines
    for i in range(5):
        y = center - inner_radius + (i * inner_radius * 2 // 4)
        draw.line([center - inner_radius - 10, y, center - inner_radius, y], 
                 fill=(255, 255, 255, 255), width=2)
        draw.line([center + inner_radius, y, center + inner_radius + 10, y], 
                 fill=(255, 255, 255, 255), width=2)
    
    # Save as ICO file with multiple sizes
    icon_sizes = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    images = []
    for ico_size in icon_sizes:
        resized = img.resize(ico_size, Image.Resampling.LANCZOS)
        images.append(resized)
    
    img.save('icon.ico', format='ICO', sizes=[(s[0], s[1]) for s in icon_sizes])
    print("Icon created successfully: icon.ico")
    
except ImportError:
    print("PIL/Pillow not installed. Creating a simple placeholder icon...")
    print("To create a proper icon, install Pillow: pip install Pillow")
    print("Then run: python create_icon.py")
    
    # Create a simple text file as placeholder
    with open('icon.ico', 'w') as f:
        f.write("Placeholder - Install Pillow and run create_icon.py to generate icon\n")

