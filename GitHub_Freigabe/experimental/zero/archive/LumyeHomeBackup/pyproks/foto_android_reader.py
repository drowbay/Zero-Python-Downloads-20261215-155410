from PIL import Image
from PIL.ExifTags import TAGS, GPSTAGS
import os

FOTO_ORDNER = "/storage/emulated/0/DCIM/Camera"

def get_exif_data(image_path):
    try:
        image = Image.open(image_path)
        exif_data = image._getexif()
        data = {}

        if not exif_data:
            return None

        for tag_id, value in exif_data.items():
            tag = TAGS.get(tag_id, tag_id)
            data[tag] = value

        return data
    except Exception as e:
        print("⚠️ Fehler bei:", image_path, e)
        return None

def get_gps_info(exif_data):
    gps_info = {}
    if not exif_data or "GPSInfo" not in exif_data:
        return None

    for key in exif_data["GPSInfo"]:
        name = GPSTAGS.get(key, key)
        gps_info[name] = exif_data["GPSInfo"][key]

    return gps_info

def convert_to_degrees(value):
    d = value[0][0] / value[0][1]
    m = value[1][0] / value[1][1]
    s = value[2][0] / value[2][1]
    return d + (m / 60.0) + (s / 3600.0)

def extract_location(gps):
    if not gps:
        return "Kein GPS"

    lat = convert_to_degrees(gps["GPSLatitude"])
    lon = convert_to_degrees(gps["GPSLongitude"])

    if gps.get("GPSLatitudeRef") != "N":
        lat = -lat
    if gps.get("GPSLongitudeRef") != "E":
        lon = -lon

    return f"{lat:.6f}, {lon:.6f}"

def analyze_photo(path):
    exif = get_exif_data(path)
    if not exif:
        return

    date = exif.get("DateTimeOriginal", "Unbekannt")
    gps = get_gps_info(exif)
    location = extract_location(gps)

    print("📷", os.path.basename(path))
    print("🕒", date)
    print("🌍", location)
    print("-" * 40)

for root, dirs, files in os.walk(FOTO_ORDNER):
    for file in files:
        if file.lower().endswith((".jpg", ".jpeg")):
            analyze_photo(os.path.join(root, file))

print("✅ Scan fertig.")
