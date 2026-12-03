"""Small, validated account icons stored alongside the rest of the account settings."""
import base64
from io import BytesIO
import warnings

from PIL import Image, ImageOps
from django import forms


def normalize_icon(upload):
    if upload.size > 2 * 1024 * 1024:
        raise forms.ValidationError('图片不能超过 2 MiB。')
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            raw = upload.read(2 * 1024 * 1024 + 1)
            if len(raw) > 2 * 1024 * 1024:
                raise ValueError()
            with Image.open(BytesIO(raw)) as probe:
                if probe.format not in {'PNG', 'JPEG', 'WEBP'} or probe.width > 2048 or probe.height > 2048 or getattr(probe, 'n_frames', 1) != 1:
                    raise ValueError()
                probe.verify()
            with Image.open(BytesIO(raw)) as image:
                icon = ImageOps.exif_transpose(image).convert('RGBA')
                icon.thumbnail((256, 256))
                # A fresh image drops metadata from the uploaded file.
                clean = Image.new('RGBA', icon.size)
                clean.paste(icon)
                output = BytesIO()
                clean.save(output, format='PNG')
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise forms.ValidationError('请选择有效的 PNG、JPEG 或 WebP 静态图片，宽高不超过 2048 像素。') from None
    return 'data:image/png;base64,' + base64.b64encode(output.getvalue()).decode('ascii')
