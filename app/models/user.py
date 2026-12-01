"""User domain model (accounts, password hashing, profile management)."""

import sqlite3
from typing import TYPE_CHECKING, Optional
from werkzeug.security import check_password_hash, generate_password_hash

from .exceptions import NotFoundError, ValidationError
from .validators import clean_text

if TYPE_CHECKING:
    from .cave import Cave


class User:
    def __init__(self, id_user: int, username: str, mdp_hash: str, mail: str):
        self.id_user = id_user
        self.username = username
        self.mdp_hash = mdp_hash
        self.mail = mail

    def check_password(self, plain_password: str) -> bool:
        return check_password_hash(self.mdp_hash, plain_password)

    def get_cave(self, db) -> "Cave":
        from .cave import Cave

        row = db.get_cave_by_user(self.id_user)
        if row is None:
            raise NotFoundError("Cellar not found for this user.")
        return Cave.from_row(row)

    def update_profile(self, db, username: str, mail: str, new_password: Optional[str] = None) -> None:
        cleaned_username = clean_text(username)
        cleaned_mail = clean_text(mail).lower()

        if not cleaned_username:
            raise ValidationError("Username cannot be empty.")
        if "@" not in cleaned_mail or "." not in cleaned_mail:
            raise ValidationError("Invalid email address.")

        new_hash = None
        if new_password:
            if len(new_password) < 4:
                raise ValidationError("Password must be at least 4 characters long.")
            new_hash = generate_password_hash(new_password)

        try:
            db.update_user(self.id_user, cleaned_username, cleaned_mail, new_hash)
        except sqlite3.IntegrityError:
            raise ValidationError("This username or email address is already in use.")

        self.username = cleaned_username
        self.mail = cleaned_mail
        if new_hash is not None:
            self.mdp_hash = new_hash

    @classmethod
    def from_row(cls, row) -> "User":
        return cls(row["id_user"], row["username"], row["mdp"], row["mail"])

    @classmethod
    def get_by_id(cls, db, id_user: int) -> Optional["User"]:
        row = db.get_user_by_id(id_user)
        return cls.from_row(row) if row else None

    @classmethod
    def register(cls, db, username: str, plain_password: str, mail: str, cave_name: Optional[str] = None) -> "User":
        cleaned_username = clean_text(username)
        cleaned_mail = clean_text(mail).lower()

        if not cleaned_username:
            raise ValidationError("Username is required.")
        if not plain_password or len(plain_password) < 4:
            raise ValidationError("Password must be at least 4 characters long.")
        if "@" not in cleaned_mail or "." not in cleaned_mail:
            raise ValidationError("Invalid email address.")

        mdp_hash = generate_password_hash(plain_password)
        final_cave_name = clean_text(cave_name) if cave_name else f"{cleaned_username}'s Cellar"

        try:
            id_user, _ = db.create_user_with_cave(cleaned_username, mdp_hash, cleaned_mail, final_cave_name)
        except sqlite3.IntegrityError:
            raise ValidationError("An account with this username or email address already exists.")

        return cls(id_user, cleaned_username, mdp_hash, cleaned_mail)

    @classmethod
    def authenticate(cls, db, identifier: str, plain_password: str) -> Optional["User"]:
        row = db.get_user_by_identifier(clean_text(identifier))
        if row is None:
            return None
        user = cls.from_row(row)
        return user if user.check_password(plain_password) else None
