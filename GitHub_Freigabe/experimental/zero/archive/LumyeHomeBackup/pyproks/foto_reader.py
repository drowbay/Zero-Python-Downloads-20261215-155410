from PIL import Image
from PIL.ExifTags import TAGS, GPSTAGS
import os

def get_exif_data(image_path):
    image = Image.open(image_path)
    exif_data = image._getexif()
    data = {}

    if not exif_data:
        return None

    for tag_id, value in exif_data.items():
        tag = TAGS.get(tag_id, tag_id)
        data[tag] = value

    return data

def get_gps_info(exif_data):
    gps_info = {}
    if "GPSInfo" not in exif_data:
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
        return "Kein GPS gefunden"

    lat = convert_to_degrees(gps["GPSLatitude"])
    lon = convert_to_degrees(gps["GPSLongitude"])

    if gps["GPSLatitudeRef"] != "N":
        lat = -lat
    if gps["GPSLongitudeRef"] != "E":
        lon = -lon

    return f"Latitude: {lat}, Longitude: {lon}"

def analyze_photo(path):
    print("📷 Datei:", path)

    exif = get_exif_data(path)
    if not exif:
        print("❌ Keine EXIF Daten gefunden\n")
        return

    date = exif.get("DateTimeOriginal", "Unbekannt")
    camera = exif.get("Model", "Unbekannt")

    gps = get_gps_info(exif)
    location = extract_location(gps)

    print("🕒 Datum/Uhrzeit:", date)
    print("📱 Kamera:", camera)
    print("🌍 Ort:", location)
    print("-" * 40)

# Beispiel: Ordner mit Fotos scannen
FOTO_ORDNER = "./fotos"

for file in os.listdir(FOTO_ORDNER):
    if file.lower().endswith((".jpg", ".jpeg", ".png")):
        analyze_photo(os.path.join(FOTO_ORDNER, file))
