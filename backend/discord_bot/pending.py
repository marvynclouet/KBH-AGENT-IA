"""
État temporaire des devis en attente de validation dans Discord.
Clé : channel_id (int) → numéro de devis (str)
"""

# channel_id -> quote_number
pending_devis: dict[int, str] = {}
