# command-line account management; there is no sign-up page, so accounts are made here.
# runs against DATABASE_URL, so point it at Neon to manage production accounts:
#   python -m app.accounts create alice
#   python -m app.accounts set-password alice
#   python -m app.accounts list
import argparse
import sys
from getpass import getpass

from app.auth import change_password, create_account
from app.database import close_pools, initialize_full_schema
from app.errors import ConflictError
from app.user_store import list_users

def _prompt_password() -> str:
    password = getpass("Password: ")
    if getpass("Repeat password: ") != password:
        sys.exit("Passwords don't match")
    return password

def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.accounts", description="Manage Workout App accounts")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("create", help="create an account").add_argument("username")
    commands.add_parser("set-password", help="change an account's password").add_argument("username")
    commands.add_parser("list", help="list accounts")
    args = parser.parse_args()

    initialize_full_schema() # the tables may not exist yet if the server has never started against this database
    try:
        if args.command == "create":
            user = create_account(args.username, _prompt_password())
            print(f"Created {user.username} (id {user.id})")
        elif args.command == "set-password":
            if not change_password(args.username, _prompt_password()):
                sys.exit(f"No account named {args.username!r}")
            print("Password changed")
        else:
            for user in list_users():
                print(f"{user.id}\t{user.username}\t{user.created_at}")
    except (ValueError, ConflictError) as e:
        sys.exit(str(e))
    finally:
        close_pools()

if __name__ == "__main__":
    main()
