import io
import json
import os

from google.auth.transport.requests import AuthorizedSession
from google.oauth2.service_account import Credentials

FOLDER_ID = os.environ["PHOTO_FOLDER_ID"]


def find_photo(post_id):
    post_id = str(post_id).strip()
    if not post_id.isdigit():
        raise ValueError("Номер публикации должен состоять из цифр")

    credentials = Credentials.from_service_account_info(
        json.loads(os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"]),
        scopes=["https://www.googleapis.com/auth/drive.readonly"],
    )
    session = AuthorizedSession(credentials)

    filename = f"{post_id}.jpg"
    query = (
        f"'{FOLDER_ID}' in parents and "
        f"name = '{filename}' and trashed = false"
    )

    response = session.get(
        "https://www.googleapis.com/drive/v3/files",
        params={"q": query, "fields": "files(id,name,mimeType)"},
        timeout=30,
    )
    response.raise_for_status()
    files = response.json().get("files", [])

    if not files:
        return None

    if len(files) != 1:
        raise ValueError(f"В папке найдено несколько файлов {filename}")

    if files[0].get("mimeType") != "image/jpeg":
        raise ValueError(f"{filename} не является изображением JPEG")

    response = session.get(
        f"https://www.googleapis.com/drive/v3/files/{files[0]['id']}",
        params={"alt": "media"},
        timeout=30,
    )
    response.raise_for_status()

    photo = io.BytesIO(response.content)
    photo.name = filename
    return photo
