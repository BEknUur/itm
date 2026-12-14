import argparse
import sys
from pathlib import Path

from firebase_admin import auth

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.core.auth import _firebase_app
from app.core.config import Settings


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Set a SafeStep Firebase custom role for a user.",
    )
    parser.add_argument("email", help="Firebase user email")
    parser.add_argument("role", choices=("customer", "operator"))
    args = parser.parse_args()

    settings = Settings()
    firebase_app = _firebase_app(settings)
    user = auth.get_user_by_email(args.email, app=firebase_app)
    claims = dict(user.custom_claims or {})
    claims["role"] = args.role
    auth.set_custom_user_claims(user.uid, claims, app=firebase_app)

    print(f"Set role '{args.role}' for {args.email}.")
    print("The user must sign out and sign in again to receive the updated claim.")


if __name__ == "__main__":
    main()
