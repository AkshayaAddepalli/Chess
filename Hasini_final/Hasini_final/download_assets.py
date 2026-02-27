import os
import requests

# Set up assets directory
ASSETS_DIR = "assets"
if not os.path.exists(ASSETS_DIR):
    os.makedirs(ASSETS_DIR)

# Chess.com Neo theme URL (same as frontend)
BASE_URL = "https://images.chesscomfiles.com/chess-themes/pieces/neo/150/"

PIECES = ["bp", "bn", "bb", "br", "bq", "bk", "wp", "wn", "wb", "wr", "wq", "wk"]

def download_assets():
    print("Downloading chess pieces...")
    for piece in PIECES:
        filename = f"{ASSETS_DIR}/{piece}.png"
        if not os.path.exists(filename):
            url = f"{BASE_URL}{piece}.png"
            try:
                response = requests.get(url, timeout=10)
                if response.status_code == 200:
                    with open(filename, "wb") as f:
                        f.write(response.content)
                    print(f"Downloaded: {piece}.png")
                else:
                    print(f"Failed to download {piece}.png (Status: {response.status_code})")
            except Exception as e:
                print(f"Error downloading {piece}.png: {e}")
        else:
            print(f"Already exists: {piece}.png")
    print("Asset download complete.")

if __name__ == "__main__":
    download_assets()
