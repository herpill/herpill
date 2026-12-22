"""Reading a photo without AI (Tesseract). Used when no AI key is set or the AI fails."""
import io
import shutil
import subprocess

from PIL import Image, ImageOps


def available() -> bool:
    return shutil.which("tesseract") is not None


def languages() -> str:
    listed = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True, timeout=10).stdout.split()
    return "+".join(code for code in ("eng", "rus") if code in listed) or "eng"


def read_text(image: Image.Image) -> str:
    gray = ImageOps.autocontrast(ImageOps.grayscale(image))
    gray.thumbnail((1800, 1800))
    buffer = io.BytesIO()
    gray.save(buffer, "PNG")
    done = subprocess.run(["tesseract", "stdin", "stdout", "-l", languages(), "--psm", "11"],
                          input=buffer.getvalue(), capture_output=True, timeout=25)
    return done.stdout.decode("utf-8", "ignore")
