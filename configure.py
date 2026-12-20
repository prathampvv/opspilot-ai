from pathlib import Path
import secrets

path = Path(__file__).with_name(".env")
if not path.exists():
    path.write_text("OPSPILOT_PASSWORD=" + secrets.token_hex(24) + "\n")
    print("Created local database password.")
else:
    print("Keeping existing .env")
