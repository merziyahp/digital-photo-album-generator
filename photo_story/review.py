"""Small, numbered review sheets backed by existing project previews."""

from pathlib import Path

from PIL import Image, ImageDraw

from . import common, project


def sheet(folder, chapter, destination, limit=24):
    folder = Path(folder).resolve()
    destination = Path(destination)
    if destination.suffix.lower() not in ('.jpg', '.jpeg'):
        raise ValueError('Save the contact sheet as a JPEG.')
    data = project.read_json(folder / 'candidates.json', {})
    event = next((e for e in data.get('events', []) if e['id'] == chapter), None)
    if event is None:
        raise ValueError('That chapter was not found. Run photo-story summary to get its ID.')
    options = [item for item in event['items'] if not item.get('missing')]
    count = min(len(options), limit)
    if not count:
        raise ValueError('That chapter has no photos to review.')
    choices = [options[index * len(options) // count] for index in range(count)]
    size, columns = 165, min(6, count)
    result = Image.new('RGB', (size * columns, (size + 23) * ((count + columns - 1) // columns)), '#f8f8f6')
    draw = ImageDraw.Draw(result)
    mapping = []
    for index, item in enumerate(choices):
        x, y = index % columns * size, index // columns * (size + 23)
        preview = (folder / item['preview']).resolve()
        if preview.is_relative_to(folder / 'previews') and preview.is_file():
            with Image.open(preview) as im:
                tile = im.convert('RGB')
                tile.thumbnail((size - 6, size - 6))
                result.paste(tile, (x + 3, y + 3))
        label = f'{index + 1}' + (' · video' if item['kind'] == 'video' else '')
        draw.text((x + 4, y + size), label, fill='#182a36')
        mapping.append({'number': index + 1, 'file': item['id'], 'kind': item['kind'], 'date': item.get('when')})
    destination.parent.mkdir(parents=True, exist_ok=True)
    result.save(destination, quality=80)
    project.write_json(destination.with_suffix('.json'), mapping)
    return {'sheet': str(destination), 'items': len(mapping), 'map': str(destination.with_suffix('.json'))}
