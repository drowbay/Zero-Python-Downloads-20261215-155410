import os
import random
from zipfile import ZipFile

# Ordner vorbereiten
output_folder = "svg_pack_lumye2_clean"
os.makedirs(output_folder, exist_ok=True)

# Basisfarben
base_colors = [
    "red", "orange", "yellow", "green", "blue", "indigo", "violet",
    "#ff69b4", "#00ffff", "#ff4500", "#7fff00", "#dda0dd", "#00ff7f", "#ffd700"
]

# 50 SVGs generieren
for i in range(50):
    filename = f"{output_folder}/lumye2_{i+1:02}.svg"
    num_circles = random.randint(3, 6)  # Qubits pro SVG
    svg_content = '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200">\n'

    # Farbkreise
    for _ in range(num_circles):
        color = random.choice(base_colors)
        cx = random.randint(20, 180)
        cy = random.randint(20, 180)
        r = random.randint(10, 40)
        svg_content += f'  <circle cx="{cx}" cy="{cy}" r="{r}" fill="{color}" />\n'

    # Kleine weiße Qubit-Symbole
    for _ in range(random.randint(1, 3)):
        cx = random.randint(20, 180)
        cy = random.randint(20, 180)
        svg_content += f'  <circle cx="{cx}" cy="{cy}" r="5" fill="white" />\n'

    svg_content += '</svg>'

    # Datei speichern
    with open(filename, "w") as f:
        f.write(svg_content)

# ZIP erstellen
zip_name = "lumye_svgs2_clean.zip"
with ZipFile(zip_name, "w") as zipf:
    for root, dirs, files in os.walk(output_folder):
        for file in files:
            zipf.write(os.path.join(root, file), arcname=file)

print(f"Fertig! {zip_name} mit 50 SVGs erstellt 🎉✨")
