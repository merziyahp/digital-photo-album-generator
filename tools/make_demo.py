"""Build a sample project with clearly synthetic, original test images."""

from pathlib import Path
import sys

from PIL import Image, ImageDraw

from photo_story import project, sharing


def landscape(path, palette, index):
    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new('RGB', (1200, 800), palette[0])
    draw = ImageDraw.Draw(image)
    x = 220 + (index * 227) % 840
    y = 130 + (index * 29) % 150
    draw.ellipse((x-67, y-67, x+67, y+67), fill=palette[1])
    for layer in range(3):
        height = 400 + 125 * layer
        ridge = [(col, height - ((col * (17 + layer * 6) + index * 139) % (160 - 32 * layer)))
                 for col in range(0, 1251, 50)]
        draw.polygon([*ridge, (1250, 800), (0, 800)], fill=palette[layer + 2])
    image.save(path, quality=90)


def main(output):
    source = output / 'Demo images'
    palettes = [
        ('#dbe8f6', '#f5c98f', '#7898b5', '#49748c', '#315763'),
        ('#fbdbcf', '#f0a56b', '#af7d82', '#946372', '#5e485d'),
        ('#dce3cb', '#f4d998', '#909f7e', '#5f785e', '#354d4a'),
    ]
    for day, title in enumerate(('Coast', 'Desert', 'Foothills'), 1):
        for index in range(12):
            name = f'202606{day:02d}_{index+8:02d}0000.jpg'
            if index in (1, 9):
                name = f'IMG-202606{day+3:02d}-WA{index:04d}.jpg'
            landscape(source / title / name, palettes[day - 1], index + day * 12)
    album = project.create(source, output / 'Demo project', 'Three summer weekends · synthetic demo', print)
    sharing.export(album, output / 'Photo Story Demo.zip')
    print(album)


if __name__ == '__main__':
    output = Path(sys.argv[1] if len(sys.argv) > 1 else 'demo-output').resolve()
    if output.exists():
        raise SystemExit('Choose a new folder for the demo.')
    main(output)
