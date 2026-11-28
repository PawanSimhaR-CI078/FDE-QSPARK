"""Shared QR generation: the payload is always the opaque booking reference."""

import io

import qrcode


def qr_image(reference):
    """Return a square Pillow QR image for a confirmed booking reference."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=13,
        border=4,
    )
    qr.add_data(str(reference))
    qr.make(fit=True)
    return qr.make_image(fill_color="black", back_color="white").convert("RGB")


def qr_png(reference):
    """PNG bytes for the existing /api/qr/generate contract."""
    out = io.BytesIO()
    qr_image(reference).save(out, format="PNG")
    return out.getvalue()
