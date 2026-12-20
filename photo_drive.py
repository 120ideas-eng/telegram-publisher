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



def find_photo_by_url(link):
    import re
    from urllib.parse import urlparse

    link = str(link or "").strip()
    if not link:
        return None

    parsed = urlparse(link)
    match = re.fullmatch(r"/file/d/([A-Za-z0-9_-]+)(?:/view)?/?", parsed.path)

    if parsed.scheme != "https" or parsed.netloc != "drive.google.com" or not match:
        raise ValueError("Нужна ссылка на файл Google Диска")

    file_id = match.group(1)
    credentials = Credentials.from_service_account_info(
        json.loads(os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"]),
        scopes=["https://www.googleapis.com/auth/drive.readonly"],
    )
    session = AuthorizedSession(credentials)

    metadata = session.get(
        f"https://www.googleapis.com/drive/v3/files/{file_id}",
        params={"fields": "id,name,mimeType"},
        timeout=30,
    )
    metadata.raise_for_status()
    info = metadata.json()

    if info.get("mimeType") not in ("image/jpeg", "image/png"):
        raise ValueError("Поддерживаются изображения JPEG и PNG")

    response = session.get(
        f"https://www.googleapis.com/drive/v3/files/{file_id}",
        params={"alt": "media"},
        timeout=30,
    )
    response.raise_for_status()

    photo = io.BytesIO(response.content)
    photo.name = info.get("name") or "photo.jpg"
    return photo
