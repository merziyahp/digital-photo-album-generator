"""Local photo album editor and static publisher."""

try:
    from pillow_heif import register_heif_opener
except ImportError:
    pass
else:
    register_heif_opener()
