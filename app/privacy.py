PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
PNG_DROP = {b"eXIf", b"tEXt", b"iTXt", b"zTXt", b"tIME"}
JPEG_DROP = {0xE1, 0xED, 0xFE}


def strip_jpeg(data):
    if not data.startswith(b"\xff\xd8"):
        return data
    out = bytearray(b"\xff\xd8")
    i = 2
    while i + 4 <= len(data) and data[i] == 0xFF:
        marker = data[i + 1]
        if marker == 0xDA:
            break
        length = int.from_bytes(data[i + 2 : i + 4], "big")
        end = i + 2 + length
        if length < 2 or end > len(data):
            return data
        if marker not in JPEG_DROP:
            out += data[i:end]
        i = end
    out += data[i:]
    return bytes(out)


def strip_png(data):
    if not data.startswith(PNG_SIGNATURE):
        return data
    out = bytearray(data[:8])
    i = 8
    while i + 12 <= len(data):
        length = int.from_bytes(data[i : i + 4], "big")
        kind = data[i + 4 : i + 8]
        end = i + 12 + length
        if end > len(data):
            return data
        if kind not in PNG_DROP:
            out += data[i:end]
        i = end
    out += data[i:]
    return bytes(out)


def strip_metadata(data, media_type):
    if media_type == "image/jpeg":
        return strip_jpeg(data)
    if media_type == "image/png":
        return strip_png(data)
    return data
