import requests
import os
from pathlib import Path
from urllib.parse import urljoin, urlparse
from typing import List, Dict


def _safe_filename(name: str) -> str:
    """Create a filesystem-safe name while preserving readable characters."""
    return "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in name)


def _download_image(img_url: str, save_path: Path) -> None:
    """Download one image URL and write bytes to the target path."""
    image_response = requests.get(img_url, timeout=15)
    image_response.raise_for_status()
    save_path.write_bytes(image_response.content)


def fetch_teacher_images(
    api_url: str,
    payload: Dict[str, str],
    download_dir: Path,
    display_images: bool = False,
) -> List[Dict[str, str]]:
    """Fetch teacher metadata from API and download each teacher image locally.

    Returns:
        A list of dictionaries containing:
        - teacher_id: unique teacher id from API
        - name: teacher name from API
        - path: local downloaded image path
    """
    response = requests.post(api_url, json=payload, timeout=10)
    response.raise_for_status()

    data = response.json()
    if not isinstance(data, list):
        raise ValueError("Expected a list response from teacher-info API.")

    download_dir.mkdir(parents=True, exist_ok=True)
    downloaded: List[Dict[str, str]] = []

    for index, item in enumerate(data, start=1):
        img_path = item.get("img")
        teacher_name = item.get("name", "teacher")
        teacher_id = item.get("id", item.get("teacher_id"))
        if not img_path or teacher_id is None:
            continue

        img_url = urljoin(api_url, img_path)
        parsed = urlparse(img_url)
        ext = Path(parsed.path).suffix or ".jpg"
        safe_name = _safe_filename(teacher_name)
        file_name = f"{index:02d}_{safe_name}{ext}"
        save_path = download_dir / file_name

        _download_image(img_url, save_path)

        if display_images and os.name == "nt":
            os.startfile(save_path)

        downloaded.append(
            {
                "teacher_id": str(teacher_id),
                "name": teacher_name,
                "path": str(save_path),
            }
        )

    return downloaded


if __name__ == "__main__":
    api_url = "http://192.168.100.107:8000/api/teacher-info/"
    download_dir = Path("downloaded_teacher_images")
    payload = {
        "username": "mabi1234",
        "cctv_id": "s1",
    }

    try:
        result = fetch_teacher_images(api_url, payload, download_dir, display_images=True)
        print(f"Downloaded {len(result)} image(s).")
        for item in result:
            print(f"Saved: {item['path']}")
    except requests.exceptions.ConnectTimeout:
        print("Connect timeout: server is unreachable or blocked by firewall.")
    except requests.exceptions.ConnectionError as exc:
        print("Connection error:", exc)
    except requests.exceptions.RequestException as exc:
        print("Request failed:", exc)
    except ValueError:
        print("Response is not valid JSON.")