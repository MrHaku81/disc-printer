DISC_MM      = 120.0
PREVIEW_PX   = 420

# Medienmodus: Disc (CD/DVD/BD) oder PVC-NFC-Karte (CR80) im MP-Tray
MEDIA_DISC = "disc"
MEDIA_PVC  = "pvc_card"
DEFAULT_MEDIA = MEDIA_DISC

# ISO/IEC 7810 ID-1 / CR80 (Kreditkartenformat). US-Vorlagen nutzen oft
# 85,725×53,975 mm (3,375×2,125 in); ISO-Nominal 85,60×53,98 mm.
CARD_W_MM = 85.60
CARD_H_MM = 53.98
CARD_CORNER_RADIUS_MM = 3.18
# Tray-Bleed: nur ~1 mm (kein Beschnitt; zu viel Bleed spritzt aufs Tray)
CARD_BLEED_MM = 0.95
CARD_SAFE_MARGIN_MM = 4.0

# NFC/RFID-Antenne (ISO/IEC 14443-1 Class 1): Spule zwischen äußerem und
# innerem Rechteck, zentriert auf der Karte. Porträts/Barcodes in die innere
# 64×34-mm-Fläche legen.
NFC_ANTENNA_OUTER_MM = (81.0, 49.0)
NFC_ANTENNA_INNER_MM = (64.0, 34.0)

# Canon MP Tray (2 Karten) — Slot-Ursprung oben links der 120×120-mm-Seite
# (gemessen an mehreren übereinstimmenden Vendor-Vorlagen).
TRAY_SLOT_A = (17.553, 3.818)    # oberer Slot
TRAY_SLOT_B = (17.553, 63.868)   # unterer Slot

# Druckbereich (Innen- und Außendurchmesser) in mm; einstellbar im Bereich
# „Druckbereich“ unter der Vorschau, gespeichert im Design.
INNER_MIN_MM = 18.0
INNER_MAX_MM = 50.0
OUTER_MIN_MM = 70.0
OUTER_MAX_MM = 120.0
SLIDER_STEP_MM = 0.5          # Regler; Zahlenfelder sind auf 0,1 mm genau

# Voreinstellungen: (innen, außen). „Neues Design“ und alte Dateien ohne
# Außendurchmesser nutzen „Standard“.
PRESET_STANDARD = (50.0, 118.0)
PRESET_FULL     = (33.0, 118.0)
DEFAULT_INNER_MM, DEFAULT_OUTER_MM = PRESET_STANDARD

# Hinweis (keine Sperre), wenn der Druck den üblichen bedruckbaren Bereich
# verlässt: außen über 118 mm liegt der unbeschichtete Rand von 12-cm-Rohlingen,
# innen unter 21 mm der Stapelring bzw. das 15-mm-Loch (hub-bedruckbare
# Rohlinge beginnen je nach Marke bei etwa 21–25 mm).
HINT_OUTER_MAX_MM = 118.0
HINT_INNER_MIN_MM = 21.0

# Hintergrundbild wird fest auf diesen Durchmesser eingepasst (unabhängig vom
# eingestellten Druckbereich, damit gespeicherte Designs gleich aussehen).
BG_FIT_MM = 118.0

# Pixels-per-mm bei 300 DPI (Referenz für Schriftgrößen-Skalierung)
PRINT_PPM = 300.0 / 25.4          # ≈ 11.81 px/mm
PRINT_PX  = round(DISC_MM * PRINT_PPM)  # 1417 px pro Achse bei 300 DPI

_PRINT_SAT      = 1.20   # Sättigungsboost für Druckausgabe
_PRINT_CONTRAST = 1.10   # Kontrastboost für Druckausgabe

APP_ID   = "de.haku.disc-printer"

# Projektseiten (Menü „Nach neuer Version suchen“ und „Über“)
REPO_URL     = "https://github.com/MrHaku81/disc-printer"
RELEASES_URL = REPO_URL + "/releases/latest"
# Sprungmarke des README-Abschnitts „Updating“
README_UPDATING_URL = REPO_URL + "#updating"
