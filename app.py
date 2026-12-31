import os
import sys
import shutil
from pathlib import Path
import webview
from compressor import find_ghostscript, detect_category, detect_asn_status, compress_pdf, get_batched_dest_dir

THRESHOLD_BYTES = int(1.80 * 1024 * 1024)  # 1,80 MB

def get_resource_path(relative_path):
    base_path = getattr(sys, '_MEIPASS', Path(__file__).parent)
    return str(Path(base_path) / relative_path)

class Api:
    def __init__(self):
        self._window = None
        self.output_dir = str(Path.home() / "Desktop" / "HASIL_PDF_STUDIO_PRO")
        self._is_processing = False

    def get_default_output(self):
        return self.output_dir

    def choose_folder(self):
        result = self._window.create_file_dialog(webview.FileDialog.FOLDER)
        if result and len(result) > 0:
            return self.scan_path(result[0])
        return {"files": [], "folder": ""}

    def choose_output_folder(self):
        result = self._window.create_file_dialog(webview.FileDialog.FOLDER)
        if result and len(result) > 0:
            self.output_dir = result[0]
            return self.output_dir
        return self.output_dir

    def scan_path(self, folder_path: str):
        p = Path(folder_path)
        files = []
        if p.exists():
            for pdf in p.rglob("*.pdf"):
                size = pdf.stat().st_size
                files.append({
                    "name": pdf.name,
                    "path": str(pdf),
                    "subfolder": str(pdf.parent.relative_to(p)) if pdf.parent != p else "Root",
                    "size": size,
                    "size_mb": round(size / (1024 * 1024), 2),
                    "category": detect_category(pdf.name),
                    "asn": detect_asn_status(pdf.name),
                    "action": "Kompres" if size > THRESHOLD_BYTES else "Lewati",
                    "status": "Menunggu"
                })
        return {"files": files, "folder": folder_path}

    def process_files(self, files, options):
        if self._is_processing:
            return {"results": [], "output_dir": self.output_dir}
        self._is_processing = True
        try:
            gs_exe = find_ghostscript()
            split_asn = options.get("split_asn", True)
            batch_size = int(options.get("batch_size", 0))
            out_root = Path(self.output_dir)
            out_root.mkdir(parents=True, exist_ok=True)

            results = []
            for f in files:
                src = Path(f["path"])
                cat = f["category"]
                asn = f["asn"]
                target_base = out_root / asn / cat if split_asn else out_root / cat
                target_dir = get_batched_dest_dir(target_base, batch_size)
                dst = target_dir / src.name

                try:
                    if f["size"] > THRESHOLD_BYTES:
                        if not gs_exe:
                            results.append({"path": f["path"], "status": "Gagal (GS tidak ditemukan)", "final_mb": f["size_mb"]})
                            continue
                        ok = compress_pdf(src, dst, gs_exe)
                        if ok:
                            new_mb = round(dst.stat().st_size / (1024 * 1024), 2)
                            results.append({"path": f["path"], "status": "Selesai", "final_mb": new_mb})
                        else:
                            shutil.copy2(src, dst)
                            results.append({"path": f["path"], "status": "Gagal Kompres (Disalin)", "final_mb": f["size_mb"]})
                    else:
                        shutil.copy2(src, dst)
                        results.append({"path": f["path"], "status": "Dilewati (Disalin)", "final_mb": f["size_mb"]})
                except Exception as e:
                    results.append({"path": f["path"], "status": f"Gagal: {e}", "final_mb": f["size_mb"]})
            return {"results": results, "output_dir": str(out_root)}
        finally:
            self._is_processing = False

if __name__ == "__main__":
    api = Api()
    ui_path = get_resource_path(os.path.join("ui", "index.html"))
    window = webview.create_window(
        "PDF Studio Pro — Pengelompok & Kompresor PDF ASN",
        ui_path,
        js_api=api,
        width=1280,
        height=760
    )
    api._window = window
    webview.start()
