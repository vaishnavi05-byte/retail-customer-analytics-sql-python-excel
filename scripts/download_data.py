"""Download the original UCI archive unchanged. No account or API key required."""
from pathlib import Path
import hashlib
import json
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
URL = 'https://archive.ics.uci.edu/static/public/352/online+retail.zip'


def main():
    raw = ROOT / 'data/raw'
    raw.mkdir(parents=True, exist_ok=True)
    archive = raw / 'online-retail.zip'
    if not archive.exists():
        with urllib.request.urlopen(URL, timeout=120) as response:
            payload = response.read()
        # Verify before writing a completed download.
        import io
        with zipfile.ZipFile(io.BytesIO(payload)) as z:
            assert z.testzip() is None, 'Corrupt source archive'
        archive.write_bytes(payload)
    with zipfile.ZipFile(archive) as z:
        # Extract exactly the expected file, without accepting archive paths.
        (raw / 'Online Retail.xlsx').write_bytes(z.read('Online Retail.xlsx'))
    expected = '43465a06f2ccf7c8b5bd2892bc7defb52f97487934fe93b16ae4c3936424676d'
    if hashlib.sha256((raw/'Online Retail.xlsx').read_bytes()).hexdigest() != expected:
        raise ValueError('Source workbook changed. Review it before rebuilding the published findings.')
    manifest = {
        'dataset': 'UCI Online Retail (352)', 'url': URL,
        'doi': 'https://doi.org/10.24432/C5BW33', 'license': 'CC BY 4.0',
        'archive_sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
        'workbook_sha256': hashlib.sha256((raw/'Online Retail.xlsx').read_bytes()).hexdigest(),
    }
    (ROOT/'reports/source_manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print('Source verified and extracted:', manifest['workbook_sha256'])


if __name__ == '__main__':
    main()
