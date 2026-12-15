import os
from zipfile import ZipFile

# Ordner vorbereiten
output_folder = "svg_pack"
os.makedirs(output_folder, exist_ok=True)

# SVG-Basis-Template
template = '''
<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200">
  <circle cx="100" cy="100" r="80" fill="{color}" />
</svg>
'''

# Farben für Vielfalt
colors = [
    "red","orange","yellow","green","blue","indigo","violet",
    "#ff69b4","#00ffff","#ff4500","#7fff00","#dda0dd","#00ff7f","#ffd700",
]

# 50 SVGs generieren
for i in range(50):
    color = colors[i % len(colors)]
    filename = f"{output_folder}/lumye_{i+1:02}.svg"
    with open(filename, "w") as f:
        f.write(template.format(color=color))

# ZIP erstellen
zip_name = "lumye_svgs.zip"
with ZipFile(zip_name, "w") as zipf:
    for root, dirs, files in os.walk(output_folder):
        for file in files:
            zipf.write(os.path.join(root, file), arcname=file)

print(f"Fertig! {zip_name} mit 50 SVGs erstellt 🎉")
