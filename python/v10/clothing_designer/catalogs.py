"""catalogs (split from the single-file script)."""



DART_ROTATION_TARGETS = [
    "French Dart (Diagonal Side-Waist)",
    "Shoulder Dart",
    "Center-Front Bust Dart",
    "Convert to Neckline / Waist Gathers",
]


TRIM_MODIFIERS = [
    "Add Circular Spiral Flounce",
    "Add Gathered Ruffle Strip (2.0x)",
    "Expand Into Knife Pleats (2.2x)",
    "Expand Into Box Pleats (2.5x)",
    "Apply Scalloped Hem Edge",
]


CATENARY_MATERIALS = ["Metal Chain", "Pearl Swag", "Macramé Cord"]


PIECE_WEAVE_OVERRIDES = [
    "Default (Global)", "Sheer Power Mesh", "Opaque Knit / Spandex",
    "Crisp Woven", "Rib Knit", "Open Linen", "Twill / Denim",
]


BOLT_WIDTHS_CM = {
    '45" Bolt (114 cm)': 114.0,
    '54" Bolt (137 cm)': 137.0,
    '60" Bolt (152 cm)': 152.0,
}


WOVEN_OCCASIONS = {
    "Casual / Everyday": {"ease_b": 6.0, "ease_w": 5.0, "ease_h": 6.0, "lined": False},
    "Beach / Resort / Swim": {"ease_b": 10.0, "ease_w": 12.0, "ease_h": 12.0, "lined": False},
    "Activewear / Athleisure": {"ease_b": -10.0, "ease_w": -8.0, "ease_h": -10.0, "lined": False},
    "Loungewear / Intimates": {"ease_b": -6.0, "ease_w": -5.0, "ease_h": -7.0, "lined": False},
    "Smart / Business Casual": {"ease_b": 5.0, "ease_w": 3.5, "ease_h": 5.0, "lined": False},
    "Business Formal / Tailored": {"ease_b": 4.0, "ease_w": 2.5, "ease_h": 4.0, "lined": True},
    "Cocktail / Semi-Formal": {"ease_b": 2.0, "ease_w": 1.5, "ease_h": 3.0, "lined": True},
    "Evening / Black Tie Gala": {"ease_b": 1.5, "ease_w": 1.0, "ease_h": 2.5, "lined": True},
    "Bridal": {"ease_b": 1.0, "ease_w": 0.5, "ease_h": 2.5, "lined": True},
}


FABRIC_PROFILES = {
    "Swimwear Tricot / Nylon-Spandex (4-Way, -18% Ease)": {"stretch_pct": 65.0, "ease_mod": -16.0, "neg_pct": -0.18, "weave": "knit"},
    "Spandex / Lycra (4-Way, -16% Ease)": {"stretch_pct": 60.0, "ease_mod": -14.0, "neg_pct": -0.16, "weave": "knit"},
    "Stretch Lace / Power Mesh (-12% Ease)": {"stretch_pct": 45.0, "ease_mod": -10.0, "neg_pct": -0.12, "weave": "sheer_mesh"},
    "Cotton Jersey (2-Way Knit, -8% Ease)": {"stretch_pct": 25.0, "ease_mod": -5.0, "neg_pct": -0.09, "weave": "knit"},
    "Rib Knit (Medium Stretch, -10% Ease)": {"stretch_pct": 40.0, "ease_mod": -9.0, "neg_pct": -0.10, "weave": "rib"},
    "Cotton Poplin (Crisp Woven)": {"stretch_pct": 0.0, "ease_mod": 2.0, "neg_pct": 0.02, "weave": "woven"},
    "Linen / Chambray (Relaxed Woven)": {"stretch_pct": 0.0, "ease_mod": 4.0, "neg_pct": 0.04, "weave": "open_woven"},
    "Silk Charmeuse / Satin (Drapey)": {"stretch_pct": 2.0, "ease_mod": 1.5, "neg_pct": 0.01, "weave": "satin"},
    "Wool Suiting / Crepe (Structured)": {"stretch_pct": 0.0, "ease_mod": 1.0, "neg_pct": 0.01, "weave": "woven"},
    "Denim / Canvas / Coutil (Heavy Woven)": {"stretch_pct": 0.0, "ease_mod": 3.0, "neg_pct": 0.03, "weave": "twill"},
}


WOVEN_STYLES = {
    "Dresses": ["Sheath Dress", "Shift Dress", "A-Line Dress", "Empire Waist Dress", "Fit-and-Flare Dress", "Bodycon Dress", "Wrap / Surplice Dress", "One-Shoulder Dress", "Bias-Cut Slip Dress", "Ballgown", "Shirtdress", "Mermaid Evening Gown", "Corset Evening Dress", "Sundress"],
    "Tops": ["Fitted Blouse", "Button-Down Shirt", "Classic Tee", "Camisole / Tank", "Halter Top", "Crop Top", "Corset / Bustier", "Wrap / Surplice Top", "One-Shoulder Top", "Tunic Top"],
    "Skirts": ["Pencil Skirt", "Straight Skirt", "A-Line Skirt", "Half-Circle Skirt", "Full-Circle Skirt", "Pleated Skirt", "Gathered / Dirndl Skirt", "Tiered Skirt", "Mermaid Skirt", "Wrap Skirt"],
    "Swimwear & Bikinis": ["Triangle Bikini Set", "Bandeau Bikini Set", "Halter Bikini Set", "Balconette / Underwire Bikini Set", "High-Waisted Retro Bikini Set", "Sporty Crop Bikini Set", "Classic One-Piece Maillot", "High-Leg / Plunge One-Piece", "Cut-Out Monokini", "Tankini Set", "Swim Bottoms Only (Tie-Side)", "Swim Bottoms Only (Pull-On)"],
    "Underwear & Intimates": ["Bikini Briefs", "Classic Full Briefs", "High-Waisted Briefs", "Hipster / Low-Rise Briefs", "Cheeky / Brazilian Cut", "Thong / G-String", "Boyshorts", "Triangle Bralette", "Balconette Bra / Bralette", "Bralette & Briefs Set"],
}


CROCHET_STYLES = {
    "Dresses": ["Beach Cover-Up Mesh Dress", "Openwork Sundress", "Granny-Panel Midi Dress", "Resort Halter Maxi Dress"],
    "Tops": ["Bralette / Festival Halter Top", "Cropped Mesh Top", "Boho Tunic Top", "Sleeveless Shell Tank"],
    "Skirts": ["Lace Beach Mini Skirt", "Resort Wrap Skirt", "Openwork Midi Skirt"],
    "Swimwear & Bikinis": ["Triangle String Bikini Set", "Halter Scallop Bikini Set", "Bandeau Tie-Front Bikini Set", "High-Waisted Crochet Bikini", "Cut-Out Crochet Monokini"],
    "Underwear & Intimates": ["Boho Triangle Bralette", "Longline Lace Bralette", "Bralette & Tie-Side Set"],
}


MACRAME_STYLES = {
    "Dresses": ["Beach Cover-Up Knot Dress", "Festival Fringe Mini Dress"],
    "Tops": ["Halter Crop Top", "Bandeau / Bralette Top", "Boho Fringe Vest / Tunic"],
    "Skirts": ["Beach Fringe Mini Skirt", "Boho Wrap Skirt"],
    "Swimwear & Bikinis": ["Triangle String Bikini Top", "Halter Fringe Bikini Set", "Tie-Side Festival Bikini Bottoms", "Cut-Out Beach Monokini"],
}


HYBRID_GARMENT_BASES = ["Mixed-Craft Dress (Bodice + Skirt + Sleeves)", "Mixed-Craft Top (Bodice + Sleeves)", "Mixed-Craft Bikini Set (Top + Bottoms)"]


ACCESSORY_STYLES = {
    "Hand & Armwear": ["16-Button Opera Gloves", "20-Button Opera Gloves", "Mousquetaire Opera Gloves (Wrist Slit)", "Evening Gauntlets", "Fingerless Lace/Mesh Gloves", "Detachable Puff Sleeves", "Detachable Bishop Sleeves", "Arm Warmers"],
    "Legwear & Hosiery": ["Thigh-High Stockings", "6-Strap Garter Belt Set", "Stirrup Tights", "Leg Warmers", "Spats / Gaiters", "Barefoot Sandals (Crochet/Macramé)"],
    "Outerwear & Capes": ["Half-Circle Cloak", "Full-Circle Cloak", "Hooded Cape (3-Piece Hood)", "Capelet", "Cropped Bolero / Shrug", "Kimono / Duster Coat", "Detachable Overskirt / Bridal Train"],
    "Corsetry & Waist": ["Overbust Victorian Corset", "Underbust Corset", "Waist Cincher / Waspie", "Obi Belt", "Chest & Waist Body Harness", "Full-Body & Thigh Harness"],
    "Headwear & Bridal": ["Peter Pan Detachable Collar", "Standing Medici Collar", "Velvet / Lace Choker", "Sun Hat (Flared Brim)", "Classic Beret", "Cathedral Bridal Veil", "Mantilla / Fingertip Veil", "Blusher Veil", "Birdcage Veil"],
    "Pants & Full-Body": ["Tailored Trousers", "Wide-Leg Palazzo Pants", "Flare Trousers", "Tailored Shorts", "Structured Jumpsuit", "Romper", "Full-Body Catsuit", "Classic Leotard"],
}


PERFORMANCE_STYLES = {
    "Pole Wear": ["Strappy Cage Pole Top & Scrunch Shorts Set", "Strappy Cage Pole Top", "High-Waist Scrunch Pole Shorts", "Pole Cut-Out Monokini", "Silicone-Grip Pole Garters"],
    "Aerial & Acro": ["Full-Body Compression Unitard", "Illusion-Mesh Aerial Leotard", "Aerial Silks Back-Protection Bodysuit"],
    "Dance & Lyrical": ["Lyrical Asymmetrical Mesh-Skirted Leotard", "Ballet Pinch-Front / Camisole Leotard", "Contemporary Draped Top & Shorts Set"],
    "Activewear & Athleisure": ["High-Impact Racerback Sports Bra", "High-Waist Compression Leggings", "Stirrup Compression Leggings", "Compression Biker Shorts", "Pleated Tennis Skort"],
}


COMPRESSION_LEVELS = {"Light / Dance Comfort (-12%)": -0.12, "Medium / Studio Standard (-16%)": -0.16, "High / Pole & Aerial Lock (-20%)": -0.20, "Extreme / Competition (-24%)": -0.24}


STRAP_OPTIONS = ["Spaghetti String Ties (Halter)", "Adjustable Bra Straps (Ring & Slider)", "Fixed Wide Straps", "Cross-Back / Racerback Straps", "Strapless / Removable", "One-Shoulder Strap", "Multi-Way Wrap Ties"]


SWIM_INTIMATE_FASTENINGS = ["String Tie-Back + Tie-Sides", "String Tie-Back (Pull-On Bottom)", "Swim G-Hook / Clasp", "Hook-and-Eye (2x3 / 3x3)", "Front Tie / Lace-Up", "O-Ring / Hardware Side Connectors", "Pullover / Pull-On (Elasticated)"]


GARMENT_CLOSURES = ["Center-Back Zip", "Invisible Side Zip", "Button Placket", "Pullover / Pull-On (Elasticated)"]


BOTTOM_COVERAGES = ["Moderate / Bikini", "Full Coverage", "Cheeky / Brazilian", "Thong / G-String", "High-Cut Leg (80s)", "Boyshort"]


CROCHET_STITCH_PATTERNS = ["Single Crochet (Tight / Opaque)", "Half-Double Crochet (Medium Density)", "Double Crochet (Vertical Post Gaps)", "Open Mesh / Filet (Sheer Windows)"]


SEAM_BADGE_MAP = {
    "Front Shoulder": "[1] SHOULDER", "Back Shoulder": "[1] SHOULDER",
    "Front Side Seam": "[2] SIDE", "Back Side Seam": "[2] SIDE",
    "Front Skirt Side Seam": "[2B] SKIRT SIDE", "Back Skirt Side Seam": "[2B] SKIRT SIDE",
    "Front Waist (net)": "[3] WAIST", "Front Skirt Waist": "[3] WAIST",
    "Back Waist (net)": "[3B] BACK WAIST", "Back Skirt Waist": "[3B] BACK WAIST",
    "Front Armhole": "[4] ARMHOLE", "Back Armhole": "[4] ARMHOLE", "Sleeve Cap": "[4] CAP",
    "Princess Seam": "[5] PRINCESS", "Back Princess Seam": "[5B] BACK PRINCESS",
    "Front Inseam": "[6] INSEAM", "Back Inseam": "[6] INSEAM",
}
