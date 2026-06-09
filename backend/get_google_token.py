"""
Script one-shot pour générer le GOOGLE_REFRESH_TOKEN.
Lance avec : python get_google_token.py

Prérequis :
  pip install google-auth-oauthlib

Dans Google Cloud Console :
  - Type d'application : "Application de bureau" (Desktop app)
  - Télécharge le JSON client secrets ou note le Client ID + Secret
"""

from google_auth_oauthlib.flow import InstalledAppFlow

CLIENT_ID = input("Client ID : ").strip()
CLIENT_SECRET = input("Client Secret : ").strip()

client_config = {
    "installed": {
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
        "redirect_uris": ["urn:ietf:wg:oauth:2.0:oob", "http://localhost"],
    }
}

SCOPES = ["https://www.googleapis.com/auth/drive"]

flow = InstalledAppFlow.from_client_config(client_config, SCOPES)
creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")

print("\n--- COPIE CES VALEURS DANS TON .env ---")
print(f"GOOGLE_REFRESH_TOKEN={creds.refresh_token}")
print("---------------------------------------")
