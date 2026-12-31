import os
import re
import shutil
import subprocess
from pathlib import Path

# Pemetaan 12 Kategori Dokumen (Urutan penting: yang lebih spesifik di atas)
DOC_CATEGORIES = [
    ("13_SPMT", [r"SPMT[_\s\-]*CPNS", r"SPMT"]),
    ("01_SK_CPNS", [r"SK[_\s\-]*CPNS", r"CPNS"]),
    ("02_SK_PNS", [r"SK[_\s\-]*PNS", r"PNS"]),
    ("03_DRH", [r"DRH"]),
    ("04_D2NP", [r"D2NP", r"D2NIP"]),
    ("05_NPKP", [r"NPKP"]),
    ("06_SKKP", [r"SKKP"]),
    ("07_IJAZAH", [r"IJAZAH", r"IJZ"]),
    ("08_TRANSKRIP", [r"TRANSKRIP", r"TRN"]),
    ("09_JABATAN", [r"SK[_\s\-]*JABATAN", r"JABATAN"]),
    ("10_DIKLAT", [r"DIKLAT", r"SERTIFIKAT"]),
    ("11_ANGKA_KREDIT", [r"ANGKA[_\s\-]*KREDIT", r"PAK"]),
    ("12_PI", [r"PINDAH[_\s\-]*INSTANSI", r"(?:^|[_\s\-])PI(?:[_\s\-\.]|$)"]),
]


def find_ghostscript():
    """Mencari gswin64c.exe di folder aplikasi lokal atau sistem Windows."""
    local_gs = Path(__file__).parent / "gs" / "gswin64c.exe"
    if local_gs.exists():
        return str(local_gs)
    for cmd in ("gswin64c", "gswin32c", "gs"):
        found = shutil.which(cmd)
        if found:
            return found
    # Cek lokasi default instalasi Ghostscript Windows
    gs_root = Path(r"C:\Program Files\gs")
    if gs_root.exists():
        for exe in gs_root.rglob("gswin64c.exe"):
            return str(exe)
    return None

def detect_category(filename: str) -> str:
    upper_name = filename.upper()
    for folder_name, patterns in DOC_CATEGORIES:
        for pat in patterns:
            if re.search(pat, upper_name):
                return folder_name
    return "99_LAINNYA"

def detect_asn_status(filename: str) -> str:
    """
    Deteksi PNS vs PPPK dari 18 digit NIP:
    Jika digit ke-13 dan ke-14 adalah '21' -> PPPK, selain itu -> PNS.
    """
    match = re.search(r"(\d{18})", filename)
    if match:
        nip = match.group(1)
        if nip[12:14] == "21":
            return "PPPK"
        return "PNS"
    return "UMUM"

def compress_pdf(input_path: Path, output_path: Path, gs_exe: str) -> bool:
    """Kompres PDF menggunakan Ghostscript ke kualitas /ebook (aman untuk teks & stempel)."""
    cmd = [
        gs_exe,
        "-sDEVICE=pdfwrite",
        "-dCompatibilityLevel=1.4",
        "-dPDFSETTINGS=/ebook",
        "-dNOPAUSE",
        "-dQUIET",
        "-dBATCH",
        "-dColorImageDownsampleType=/Bicubic",
        "-dColorImageResolution=130",
        "-dGrayImageDownsampleType=/Bicubic",
        "-dGrayImageResolution=130",
        f"-sOutputFile={str(output_path)}",
        str(input_path),
    ]
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    return result.returncode == 0 and output_path.exists()

def get_batched_dest_dir(base_dir: Path, batch_size: int) -> Path:
    """Jika batch_size > 0, otomatis pecah ke Batch_1, Batch_2, dst."""
    if batch_size <= 0:
        base_dir.mkdir(parents=True, exist_ok=True)
        return base_dir

    batch_num = 1
    while True:
        candidate = base_dir / f"Batch_{batch_num}"
        if not candidate.exists():
            candidate.mkdir(parents=True, exist_ok=True)
            return candidate
        count = sum(1 for p in candidate.iterdir() if p.is_file())
        if count < batch_size:
            return candidate
        batch_num += 1
