# -*- coding: utf-8 -*-
"""
Ebook Converter - offline converter for Windows (with Clawd, the Claude mascot).

Three modes:
  1. Any ebook/text format  ->  PDF   (the program recognises the format by itself)
  2. PDF                    ->  any format you pick (EPUB, MOBI, ...)
  3. Custom                 ->  you pick BOTH the starting and the final format

How it is built (in plain words):
  * The window you see is a web page (folder "ui"), shown in an app-style Microsoft Edge window
    (no address bar, no tabs). The page is only a "face".
  * This Python program is the "brain". It runs a tiny server that listens ONLY on your own
    computer (127.0.0.1), so nothing is reachable from the internet and nothing is uploaded.
  * The real conversion is done by Calibre's command-line tool "ebook-convert".
"""

# ---------------------------------------------------------------------------
# PART 1: Tools we borrow from Python (all built in, nothing to install)
# ---------------------------------------------------------------------------
import atexit                  # run a clean-up when the program ends
import ctypes                  # talk to Windows (sharp dialogs, known folders)
import json                    # the page and the program talk in JSON messages
import os                      # work with files and folders
import pathlib                 # turn a file path into a web address
import posixpath               # tidy up web-style paths (a/b/../c)
import re                      # simple text searching
import secrets                 # make a random secret key
import shutil                  # copy files, find programs
import subprocess              # run another program (ebook-convert, Edge)
import sys                     # information about the system
import tempfile                # make temporary folders
import threading               # do several things at once
import time                    # clocks and waiting
import urllib.parse            # read web addresses
import urllib.request          # (only used to ask our OWN server "are you alive?")
import uuid                    # make unique ids
import webbrowser              # open the Calibre website (only when you click)
import zipfile                 # peek inside EPUB/DOCX files (they are zip files)
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# ---------------------------------------------------------------------------
# PART 2: Settings (easy to change)
# ---------------------------------------------------------------------------
FROZEN = getattr(sys, "frozen", False)                      # True when running as the packaged "Ebook Converter.exe"
APP_DIR = getattr(sys, "_MEIPASS", None) if FROZEN else None
APP_DIR = APP_DIR or os.path.dirname(os.path.abspath(__file__))
UI_DIR = os.path.join(APP_DIR, "ui")                       # the page: index.html, app.js ...
DATA_DIR = os.path.join(os.environ.get("LOCALAPPDATA", APP_DIR), "EbookConverter")  # small private files
CALIBRE_URL = "https://calibre-ebook.com/download_windows"  # official site only

INPUT_FORMATS = ["azw3", "epub", "fb2", "mobi", "txt", "rtf", "pdf", "docx", "html"]    # we can READ
OUTPUT_FORMATS = ["pdf", "epub", "mobi", "azw3", "fb2", "txt", "rtf", "docx", "htmlz"]  # we can WRITE
MODE1_FORMATS = ["azw3", "epub", "fb2", "mobi", "txt", "rtf"]   # mode 1 accepts these (PDF is skipped)

# Some formats have more than one file ending. This maps each ending to a format.
EXTENSION_TO_FORMAT = {
    "azw3": "azw3", "azw": "azw3", "epub": "epub", "fb2": "fb2",
    "mobi": "mobi", "prc": "mobi", "txt": "txt", "rtf": "rtf",
    "pdf": "pdf", "docx": "docx", "html": "html", "htm": "html",
}
FORMAT_TO_EXTENSIONS = {"azw3": ["azw3", "azw"], "mobi": ["mobi", "prc"], "html": ["html", "htm"]}

# Page settings for PDF output: A4 paper, normal margins (56 points = about 2 cm).
PDF_OPTIONS = [
    "--paper-size", "a4",
    "--pdf-page-margin-left", "56", "--pdf-page-margin-right", "56",
    "--pdf-page-margin-top", "56", "--pdf-page-margin-bottom", "56",
    "--pdf-page-numbers",
    # "Microsoft YaHei" ships with Windows and shows both Latin accents and Chinese.
    "--pdf-standard-font", "sans",
    "--pdf-sans-family", "Microsoft YaHei",
    "--pdf-default-font-size", "14",
]
TXT_OPTIONS = ["--paragraph-type", "auto", "--formatting-type", "heuristic"]   # readable text files

# FAST PDF ROUTE: Calibre turns the book into one web page (about 1 second), then Microsoft Edge prints that page to
# PDF (about 10x faster than Calibre's own PDF maker on big or Chinese books). If anything goes wrong, the program
# quietly falls back to Calibre's own PDF maker. Set this to False to always use Calibre only.
FAST_PDF = True
# AI READER (optional): Marker, installed in its own private folder. It reads a PDF with models on the graphics card
# (headings, paragraphs, tables, scanned pages) and writes clean HTML; Calibre then turns that HTML into the format
# you chose. If Marker is missing or fails for any reason, the normal Calibre route is used instead.
# The AI reader lives in your home folder, NOT in AppData: some setups (for example a program started from the
# Microsoft Store version of Claude) get a private hidden copy of AppData, so the app would not see the files there.
MARKER_PY = os.path.join(os.path.expanduser("~"), "EbookConverterData", "marker_env", "Scripts", "python.exe")
# We start Marker through its Python (not marker_single.exe): Windows Application Control can block the small
# .exe launcher that pip creates, while the Python itself is allowed.
MARKER_CMD = [MARKER_PY, "-c", "import sys;from marker.scripts.convert_single import convert_single_cli as c;"
                               "sys.argv=['marker_single']+sys.argv[1:];c()"]
MARKER_MAX_SECONDS = 25 * 60
# The Microsoft Store version leaves the AI reader out (it needs a separate 5 GB install). The Store build
# contains a file called store_build.txt next to this program; when it is there, the AI reader is switched off.
AI_READER_ALLOWED = not os.path.isfile(os.path.join(os.path.dirname(os.path.abspath(__file__)), "store_build.txt"))
PRINT_LOCK = threading.Lock()                               # only one Edge may use the printing profile at a time
PRINT_PROFILE = os.path.join(DATA_DIR, "print_profile")   # Edge keeps its settings here, so it starts faster each time
# Page style for the fast route (A4, about 2 cm margins, page number at the bottom, a font that shows Chinese too).
FAST_PDF_CSS = (
    '<style>@page{size:A4;margin:19mm 19.7mm 20mm;'
    '@bottom-center{content:counter(page);font:9pt "Microsoft YaHei","Segoe UI",sans-serif;color:#555}}'
    '@page ecfirst{margin:0;@bottom-center{content:none}}'                  # the cover page: no margins, no number
    'html{font-size:14px}'                                                     # the same text size Calibre's own PDF uses
    'body,p,div,span,li,td,th,h1,h2,h3,h4,h5,h6,blockquote,pre{font-family:"Microsoft YaHei","Segoe UI",sans-serif!important}'
    'img{max-width:100%;height:auto}'
    '.ec-file,.ec-file *{line-height:1.19!important}'                         # same line spacing as Calibre's own PDF
    '.ec-cover{page:ecfirst;break-after:page;width:210mm;height:297mm;margin:0;padding:0}'
    '.ec-cover img{display:block;width:210mm;height:297mm;max-width:none;object-fit:contain}'
    '.ec-file{break-before:page}.ec-file:first-of-type{break-before:auto}</style>'   # every book file (chapter) starts a new page
)


def build_single_page(oeb_dir):
    """Join the book's files (in reading order) into ONE web page, so Edge can print it in one go, but keep
    what Calibre's own PDF maker does: the cover as the first page, and every file (chapter) on a new page.
    Returns the path of the page, or None if this book has a layout we do not handle (then Calibre takes over)."""
    import html as html_lib
    import xml.etree.ElementTree as ET
    opf = os.path.join(oeb_dir, "content.opf")
    if not os.path.isfile(opf):
        return None
    ns = {"o": "http://www.idpf.org/2007/opf"}
    root = ET.parse(opf).getroot()
    manifest = {i.get("id"): i.get("href") for i in root.findall(".//o:manifest/o:item", ns)}
    spine = [manifest.get(r.get("idref")) for r in root.findall(".//o:spine/o:itemref", ns)]
    spine = [urllib.parse.unquote(h) for h in spine if h]
    if not spine or any("\\" in h or ".." in h.split("/") for h in spine):
        return None

    def rebase(markup, folder):
        """Files may sit in sub-folders (text/part0001.html). Once joined into one page in the book's main
        folder, their picture and link addresses must be written relative to that main folder."""
        if not folder:
            return markup

        def fix(m):
            attr, quote, val = m.group(1), m.group(2), m.group(3)
            if not val or val.startswith("#") or re.match(r"^[a-zA-Z][\w+.-]*:", val):
                return m.group(0)
            path, sep, frag = val.partition("#")
            return "%s=%s%s%s%s" % (attr, quote, posixpath.normpath(posixpath.join(folder, path)), sep + frag, quote)
        return re.sub(r"\b(src|href|xlink:href)=([\"'])([^\"']*)\2", fix, markup)
    cover_id = next((m.get("content") for m in root.findall(".//o:metadata/o:meta", ns) if m.get("name") == "cover"), None)
    cover = urllib.parse.unquote(manifest.get(cover_id) or "") if cover_id else ""
    heads, bodies, seen = [], [], set()
    for idx, name in enumerate(spine):
        with open(os.path.join(oeb_dir, name), "r", encoding="utf-8", errors="replace") as f:
            text = f.read()
        folder = posixpath.dirname(name)
        for tag in re.findall(r"<link\b[^>]*>|<style\b.*?</style>", text, flags=re.S | re.I):
            tag = rebase(tag, folder)
            if tag not in seen:
                seen.add(tag)
                heads.append(tag)
        m = re.search(r"<body\b[^>]*>(.*)</body>", text, flags=re.S | re.I)
        body = m.group(1) if m else text
        # Calibre writes XML-style empty tags such as <a id="x"/>; a web page reads those as OPEN tags and would
        # swallow the text after them. Turn them into explicit pairs: <a id="x"></a>.
        body = re.sub(r"<(?!(?:br|img|hr|input|meta|link|col|area|base|param|source|wbr|track|embed)\b)"
                      r"([a-zA-Z][\w:.-]*)((?:\s[^<>]*?)?)\s*/>", r"<\1\2></\1>", body, flags=re.I)
        bodies.append((name, rebase(body, folder)))
    if cover and os.path.isfile(os.path.join(oeb_dir, cover)) and cover not in bodies[0][1]:
        cover_html = '<div class="ec-cover"><img src="%s" alt=""></div>' % html_lib.escape(urllib.parse.quote(cover))
    else:
        cover_html = ""
    parts = []
    for idx, (name, body) in enumerate(bodies):
        parts.append('<div class="ec-file" id="ec-file-%d">%s</div>' % (idx, body))
    page = "\n".join(parts)
    for idx, name in enumerate(spine):          # links between files become links inside the one page
        for form in {name, urllib.parse.quote(name)}:          # plain and %-encoded spellings of the file name
            esc = re.escape(form)
            page = re.sub(r'href="%s#' % esc, 'href="#', page)
            page = re.sub(r'href="%s"' % esc, 'href="#ec-file-%d"' % idx, page)
    title = re.search(r"<dc:title>(.*?)</dc:title>", open(opf, encoding="utf-8", errors="replace").read(), flags=re.S)
    out = ('<!DOCTYPE html><html><head><meta charset="utf-8"><title>%s</title>%s%s</head><body>%s%s</body></html>'
           % (title.group(1) if title else "Book", "\n".join(heads), FAST_PDF_CSS, cover_html, page))
    path = os.path.join(oeb_dir, "ec_single.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(out)
    return path

MAX_SECONDS_PER_FILE = 30 * 60          # give up on one file after 30 minutes
MAX_UPLOAD_BYTES = 2 * 1024 ** 3        # dropped files larger than 2 GB are refused
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)   # keep black console windows away
# Calibre's PDF engine uses a lot of processor power. Running it at "below normal" priority means the
# window (buttons, Clawd, progress bar) always gets the CPU first, so the app stays smooth while converting.
CALIBRE_FLAGS = NO_WINDOW | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0x4000)


# ---------------------------------------------------------------------------
# PART 3: Finding Calibre on this computer
# ---------------------------------------------------------------------------
def find_ebook_convert():
    """Look for ebook-convert.exe in Calibre's usual places. Returns a path or None."""
    candidates = []
    for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"),
                 os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs")):
        if base:
            candidates.append(os.path.join(base, "Calibre2", "ebook-convert.exe"))
    for path in candidates:
        if os.path.isfile(path):
            return path
    return shutil.which("ebook-convert")      # last try: is it on the PATH?


def calibre_version(path):
    """Ask Calibre for its version number (for display only). Returns e.g. '9.19.0' or None."""
    try:
        out = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=25,
                             creationflags=NO_WINDOW).stdout
        m = re.search(r"calibre ([\d.]+)", out)
        return m.group(1) if m else None
    except Exception:
        return None


def documents_folder():
    """The user's real Documents folder (it may be moved by OneDrive)."""
    try:
        buf = ctypes.create_unicode_buffer(260)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) == 0:   # 5 = My Documents
            return buf.value
    except Exception:
        pass
    return os.path.join(os.path.expanduser("~"), "Documents")


# ---------------------------------------------------------------------------
# PART 4: Recognising a file's real format
# ---------------------------------------------------------------------------
def detect_format(path):
    """
    Work out what a file REALLY is.
    Step 1: the ending (.epub, .txt ...) must be one we know, otherwise return None.
    Step 2: peek inside the file, because a file can have the wrong ending.
    """
    ext = os.path.splitext(path)[1].lower().lstrip(".")
    by_extension = EXTENSION_TO_FORMAT.get(ext)
    if by_extension is None:
        return None
    try:
        with open(path, "rb") as f:
            head = f.read(4096)
    except OSError:
        return by_extension
    if head.startswith(b"%PDF"):
        return "pdf"
    if head.startswith(b"{\\rtf"):
        return "rtf"
    if len(head) >= 68 and head[60:68] in (b"BOOKMOBI", b"TEXtREAd"):
        return by_extension if by_extension in ("mobi", "azw3") else "mobi"   # same label inside
    if head.startswith(b"PK"):                       # a zip file: EPUB or DOCX?
        try:
            with zipfile.ZipFile(path) as z:
                names = z.namelist()
                if "mimetype" in names and b"epub" in z.read("mimetype"):
                    return "epub"
                if "word/document.xml" in names:
                    return "docx"
        except (zipfile.BadZipFile, OSError):
            pass
    low = head.lower()
    if b"<fictionbook" in low:
        return "fb2"
    if b"<html" in low or b"<!doctype html" in low:
        return "html"
    return by_extension


def guess_text_encoding(path):
    """Pick the right text encoding so accents and Chinese show correctly."""
    with open(path, "rb") as f:
        raw = f.read()
    for enc in ("utf-8", "gb18030", "big5", "cp1252"):   # UTF-8 first, then fallbacks
        try:
            raw.decode(enc)
            return enc
        except UnicodeDecodeError:
            continue
    return "utf-8"


# ---------------------------------------------------------------------------
# PART 5: Never overwrite an existing file
# ---------------------------------------------------------------------------
def unique_path(folder, base_name, ext):
    """Return folder/base.ext, or folder/base (1).ext, (2) ... if it already exists."""
    candidate = os.path.join(folder, f"{base_name}.{ext}")
    n = 1
    while os.path.exists(candidate):
        candidate = os.path.join(folder, f"{base_name} ({n}).{ext}")
        n += 1
    return candidate


def move_without_overwrite(temp_file, folder, base_name, ext):
    """Move the finished file into place. If the name got taken meanwhile, renumber."""
    while True:
        target = unique_path(folder, base_name, ext)
        try:
            os.rename(temp_file, target)    # on Windows this FAILS if target exists = safe
            return target
        except FileExistsError:
            continue


def _copy_into(temp_file, folder):
    """Copy the finished file into the destination folder under a hidden temporary name."""
    ext = os.path.splitext(temp_file)[1]
    holder = os.path.join(folder, f".converting_{os.getpid()}_{threading.get_ident()}{ext}")
    shutil.copyfile(temp_file, holder)
    return holder


# ---------------------------------------------------------------------------
# PART 6: Converting ONE file. Returns (status, reason, saved_path)
#         status is "done", "skipped" or "failed"; saved_path is only set when done
# ---------------------------------------------------------------------------
def run_calibre(cmd, job, limit=None, env=None):
    """Run a program (ebook-convert, or Edge for printing) and wait for it. Stops early if the user presses Cancel.
    Returns (finished, returncode, output_text). finished=False means it was cancelled/timed out."""
    limit = limit or MAX_SECONDS_PER_FILE
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            encoding="utf-8", errors="replace", creationflags=CALIBRE_FLAGS, env=env)
    started, text = time.time(), ""
    while True:
        try:
            out, err = proc.communicate(timeout=0.3)
            return True, proc.returncode, (out or "") + "\n" + (err or "")
        except subprocess.TimeoutExpired:
            pass
        cancelled = job is not None and job.cancel.is_set()
        if cancelled or time.time() - started > limit:
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True,
                           creationflags=NO_WINDOW)          # stop Calibre and anything it started
            try:
                proc.communicate(timeout=5)
            except Exception:
                pass
            return False, None, "cancelled" if cancelled else "timeout"


def warm_up_printer():
    """Right after the app starts, print one tiny page in the background. The first time Windows starts Edge it is
    slow (it checks files and sets up its profile); doing that now means your first real book is not the one that waits."""
    try:
        edge = find_browser()
        if not FAST_PDF or not edge:
            return
        folder = os.path.join(PRINT_PROFILE, "warm_up")        # the same two small files every time, so nothing piles up
        os.makedirs(folder, exist_ok=True)
        page = os.path.join(folder, "w.html")
        with open(page, "w", encoding="utf-8") as f:
            f.write("<html><body>warm-up</body></html>")
        with PRINT_LOCK:
            subprocess.run([edge, "--headless=new", "--disable-gpu", "--disable-extensions", "--no-first-run",
                            "--no-default-browser-check", "--edge-skip-compat-layer-relaunch",
                            "--user-data-dir=" + PRINT_PROFILE, "--no-pdf-header-footer",
                            "--print-to-pdf=" + os.path.join(folder, "w.pdf"), pathlib.Path(page).as_uri()],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                           creationflags=CALIBRE_FLAGS, timeout=90)
    except Exception:
        pass                                    # a warm-up is only a bonus; never a problem


def marker_available():
    if not AI_READER_ALLOWED:
        return False
    env = os.path.dirname(os.path.dirname(MARKER_PY))
    return os.path.isfile(MARKER_PY) and os.path.isdir(os.path.join(env, "Lib", "site-packages", "marker"))


def ai_pdf_to_other(ebook_convert, source_pdf, out_fmt, work_dir, job):
    """PDF -> other format through Marker. Returns ("ok", file), ("final", (status, reason)) or ("fallback", None)."""
    if not marker_available():
        return "fallback", None
    try:
        md_dir = os.path.join(work_dir, "marker_out")
        cmd = MARKER_CMD + [source_pdf, "--output_dir", md_dir, "--output_format", "html", "--mode", "fast"]
        finished, code, text = run_calibre(cmd, job, limit=MARKER_MAX_SECONDS,
                                          env=dict(os.environ, PYTHONIOENCODING="utf-8", HF_HUB_DISABLE_PROGRESS_BARS="1"))
        if not finished:
            if text == "cancelled":
                return "final", ("skipped", "Cancelled while this file was being converted.")
            return "fallback", None
        html = None
        for root, _dirs, names in os.walk(md_dir):
            for n in names:
                if n.lower().endswith(".html"):
                    html = os.path.join(root, n)
        if code != 0 or not html or os.path.getsize(html) < 200:
            return "fallback", None
        final = os.path.join(work_dir, "ai_output." + out_fmt)
        cmd = [ebook_convert, html, final, "--input-encoding", "utf-8",
               "--chapter", "//h:h2", "--level1-toc", "//h:h2"]
        finished, code, text = run_calibre(cmd, job)
        if not finished:
            if text == "cancelled":
                return "final", ("skipped", "Cancelled while this file was being converted.")
            return "fallback", None
        if code == 0 and os.path.isfile(final) and os.path.getsize(final) > 0:
            return "ok", final
    except Exception:
        pass
    return "fallback", None


def fast_pdf(ebook_convert, source, real, path, work_dir, job, engine="auto"):
    """The fast route to PDF. Returns ("ok", pdf_path), ("final", (status, reason)) when the answer is already
    known (cancelled, copy-protected), or ("fallback", None) when we should use Calibre's own PDF maker instead."""
    edge = find_browser()
    if not FAST_PDF or not edge or engine == "calibre":      # engine "calibre" = the user chose Calibre only
        return "fallback", None
    try:
        bundle = os.path.join(work_dir, "book.oeb")      # a folder with the book's files, in reading order
        cmd = [ebook_convert, source, bundle]
        if real == "txt":
            cmd += ["--input-encoding", guess_text_encoding(path)] + TXT_OPTIONS
        finished, code, text = run_calibre(cmd, job)
        if not finished:
            if text == "cancelled":
                return "final", ("skipped", "Cancelled while this file was being converted.")
            return "final", ("failed", "Took too long (over 30 minutes) and was stopped.")
        if "drm" in text.lower():
            return "final", ("failed", "This book is copy-protected (DRM) and cannot be converted. "
                                       "This tool does not remove DRM.")
        if code != 0 or not os.path.isdir(bundle):
            return "fallback", None
        styled = build_single_page(bundle)
        if not styled:
            return "fallback", None
        pdf = os.path.join(work_dir, "output.pdf")
        # --edge-skip-compat-layer-relaunch: inside an installed (Store-style) package, Edge sometimes
        # restarts itself and the first copy quits at once without making the PDF. This flag stops that.
        cmd = [edge, "--headless=new", "--disable-gpu", "--disable-extensions", "--no-first-run",
               "--no-default-browser-check", "--edge-skip-compat-layer-relaunch", "--user-data-dir=" + PRINT_PROFILE,
               "--no-pdf-header-footer", "--print-to-pdf=" + pdf, pathlib.Path(styled).as_uri()]
        for attempt in range(2):               # if Edge quits without a PDF, try once more before the slow way
            with PRINT_LOCK:                   # wait here if the start-up warm-up is still using the profile
                finished, code, text = run_calibre(cmd, job, limit=15 * 60)
            if not finished:
                if text == "cancelled":
                    return "final", ("skipped", "Cancelled while this file was being converted.")
                return "fallback", None
            if os.path.isfile(pdf) and os.path.getsize(pdf) > 1000:
                return "ok", pdf
            time.sleep(1)
    except Exception:
        pass                                   # any surprise: use the slow but safe way
    return "fallback", None


def convert_one(ebook_convert, path, mode, chosen_in, chosen_out, out_folder, job=None, engine="auto"):
    if not os.path.isfile(path):
        return "failed", "The file could not be found (was it moved or deleted?).", None

    real = detect_format(path)
    if real is None:
        return "skipped", "Unsupported file type. Please choose one of the supported formats.", None

    # Decide the input and output format according to the mode.
    if mode == 1:
        out_fmt = "pdf"
        if real == "pdf":
            return "skipped", "Already a PDF.", None
        if real not in MODE1_FORMATS:
            return "skipped", f"'.{real}' is not supported in this mode "\
                              f"(supported: {', '.join(f.upper() for f in MODE1_FORMATS)}).", None
    elif mode == 2:
        out_fmt = chosen_out
        if real != "pdf":
            return "skipped", "This mode only accepts PDF files.", None
    else:  # mode 3
        out_fmt = chosen_out
        if real != chosen_in:
            return "skipped", f"This looks like a {real.upper()} file, not {chosen_in.upper()}.", None

    if real == out_fmt:
        return "skipped", f"Already a {out_fmt.upper()}.", None

    base = os.path.splitext(os.path.basename(path))[0]
    folder = out_folder or os.path.dirname(path)
    try:
        os.makedirs(folder, exist_ok=True)
    except OSError as e:
        return "failed", f"Cannot use the output folder: {e}", None

    work_dir = tempfile.mkdtemp(prefix="ebook_conv_")     # private scratch folder
    try:
        # Calibre decides the input type from the file ending, so if the ending is
        # wrong (or odd, like .prc) we hand it a correctly named copy.
        source = path
        if os.path.splitext(path)[1].lower() != "." + real:
            source = os.path.join(work_dir, "input." + real)
            shutil.copyfile(path, source)

        temp_out = os.path.join(work_dir, "output." + out_fmt)
        if out_fmt == "pdf":
            how, found = fast_pdf(ebook_convert, source, real, path, work_dir, job, engine)
            if how == "final":
                return found[0], found[1], None
            if how == "ok":
                final = move_without_overwrite(_copy_into(found, folder), folder, base, "pdf")
                return "done", f"Saved as: {os.path.basename(final)}", final
        if real == "pdf" and out_fmt != "pdf" and engine == "ai":
            how, found = ai_pdf_to_other(ebook_convert, source, out_fmt, work_dir, job)
            if how == "final":
                return found[0], found[1], None
            if how == "ok":
                final = move_without_overwrite(_copy_into(found, folder), folder, base, out_fmt)
                return "done", f"Saved as: {os.path.basename(final)} (read with the AI reader)", final
        cmd = [ebook_convert, source, temp_out]
        if out_fmt == "pdf":
            cmd += PDF_OPTIONS
        if real == "txt":
            cmd += ["--input-encoding", guess_text_encoding(path)]
            if out_fmt == "pdf":
                cmd += TXT_OPTIONS

        try:
            finished, code, output_text = run_calibre(cmd, job)
        except OSError as e:
            return "failed", f"Could not start Calibre: {e}", None
        if not finished:
            if output_text == "cancelled":
                return "skipped", "Cancelled while this file was being converted.", None
            return "failed", "Took too long (over 30 minutes) and was stopped.", None

        # DRM = copy protection. We never try to remove it, we only explain.
        if "drm" in output_text.lower():
            return "failed", ("This book is copy-protected (DRM) and cannot be converted. "
                              "This tool does not remove DRM."), None
        if code != 0 or not os.path.isfile(temp_out):
            lines = [l.strip() for l in output_text.splitlines() if l.strip()]
            detail = lines[-1] if lines else "Unknown error."
            return "failed", f"Calibre could not convert this file. ({detail[:200]})", None

        # A scanned PDF is only pictures, so Calibre finds no text and writes an empty file. Say so instead of "done".
        if real == "pdf" and out_fmt == "txt" and os.path.getsize(temp_out) < 20:
            tip = " Choose the engine 'AI reader (Marker)' in the top bar to read scanned pages." if marker_available() else ""
            return "failed", "No text was found in this PDF. It is probably a scan (pictures of pages)." + tip, None
        # Move the finished file into place, adding a number if the name is already taken.
        final = move_without_overwrite(_copy_into(temp_out, folder), folder, base, out_fmt)
        note = " (Note: PDFs have a fixed layout, so the result may look less tidy.)" if real == "pdf" else ""
        return "done", f"Saved as: {os.path.basename(final)}{note}", final
    except Exception as e:                                  # any surprise: report, don't crash
        return "failed", f"Unexpected problem: {e}", None
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)         # always clean the scratch folder


# ---------------------------------------------------------------------------
# PART 7: The program's memory (what the page asked for) and the conversion job
# ---------------------------------------------------------------------------
class Core:
    """Everything the server needs to remember while the app is open."""
    def __init__(self):
        self.token = secrets.token_urlsafe(24)       # secret key: only our own page knows it
        self.port = 0
        self.ebook_convert = find_ebook_convert()
        self.version = None
        self.files = {}                              # id -> {"path", "name", "staged"}
        self.saved = set()                           # files we created (only these can be "shown")
        self.jobs = {}                               # id -> Job
        self.last_ping = time.time()
        self.pinged = False
        self.bye_at = 0.0                            # when a window last told us "I was closed"
        self.stage_dir = None                        # where dropped files are kept temporarily
        self.dialog_lock = threading.Lock()          # only one file window at a time
        self.docs_out = os.path.join(documents_folder(), "Ebook Converter")
        self.look_up_version()
        threading.Thread(target=self._warm_up, daemon=True).start()

    def look_up_version(self):
        """Ask Calibre for its version in the BACKGROUND, so the window never waits for it."""
        self.version = None
        if self.ebook_convert:
            threading.Thread(target=lambda: setattr(self, "version", calibre_version(self.ebook_convert) or ""),
                             daemon=True).start()

    def _warm_up(self):
        """Load the file-picker code now, so the first 'Choose files' opens instantly."""
        try:
            import tkinter                      # noqa: F401
            from tkinter import filedialog      # noqa: F401
        except Exception:
            pass
        warm_up_printer()

    def staging(self):
        if not self.stage_dir:
            self.stage_dir = tempfile.mkdtemp(prefix="ebook_drop_")
        return self.stage_dir

    def register(self, path, staged=False):
        if not staged:                               # the same file chosen twice keeps ONE id
            for old_id, old in self.files.items():
                if not old["staged"] and os.path.normcase(old["path"]) == os.path.normcase(path):
                    return {"id": old_id, "name": old["name"], "fmt": detect_format(path) or "?", "staged": False}
        fid = uuid.uuid4().hex[:12]
        self.files[fid] = {"path": path, "name": os.path.basename(path), "staged": staged}
        fmt = detect_format(path)
        return {"id": fid, "name": os.path.basename(path), "fmt": fmt or "?", "staged": staged}


CORE = Core()


class Job:
    """One press of the Convert button: runs the files one after the other in the background."""
    def __init__(self, items, mode, in_fmt, out_fmt, folder, engine="auto"):
        self.items, self.mode, self.in_fmt, self.out_fmt, self.folder = items, mode, in_fmt, out_fmt, folder
        self.engine = engine                         # "auto" (fast, with fallback), "calibre" (Calibre only) or "ai" (Marker for PDFs)
        self.results, self.index, self.current = [], 0, ""
        self.state = "running"                       # running -> finished / cancelled
        self.cancel = threading.Event()
        self.lock = threading.Lock()

    def run(self):
        total = len(self.items)
        for i, item in enumerate(self.items):
            if self.cancel.is_set():
                self._add(item["name"], "skipped", "Stopped before this file started.", None)
                continue
            with self.lock:
                self.index, self.current = i, item["name"]
            # dropped files have no "original folder", so they go to a default folder
            folder = self.folder or (CORE.docs_out if item["staged"] else None)
            status, reason, saved = convert_one(CORE.ebook_convert, item["path"], self.mode,
                                                self.in_fmt, self.out_fmt, folder, self, self.engine)
            if saved:
                CORE.saved.add(os.path.normcase(os.path.normpath(saved)))
            self._add(item["name"], status, reason, saved)
        with self.lock:
            self.state = "cancelled" if self.cancel.is_set() else "finished"
            self.index = total

    def _add(self, name, status, reason, saved):
        with self.lock:
            self.results.append({"name": name, "status": status, "reason": reason, "path": saved})

    def snapshot(self, since):
        with self.lock:
            return {"state": self.state, "index": self.index, "total": len(self.items),
                    "current": self.current, "results": self.results[since:], "count": len(self.results)}


# ---------------------------------------------------------------------------
# PART 8: Native "choose files / choose folder" windows (Windows' own dialogs)
# ---------------------------------------------------------------------------
def _filetypes(mode, in_fmt):
    if mode == 1:
        exts = [e for f in MODE1_FORMATS for e in FORMAT_TO_EXTENSIONS.get(f, [f])]
        return [("Supported ebooks and text", " ".join(f"*.{e}" for e in exts)), ("All files", "*.*")]
    fmt = "pdf" if mode == 2 else in_fmt
    exts = FORMAT_TO_EXTENSIONS.get(fmt, [fmt])
    return [(f"{fmt.upper()} files", " ".join(f"*.{e}" for e in exts)), ("All files", "*.*")]


# The packaged app has no tkinter, so the windows are Windows' own File Explorer dialogs, opened through
# PowerShell (which is part of Windows). A hidden always-on-top "owner" makes sure they appear above the app.
_DIALOG_SCRIPT = r'''
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName System.Windows.Forms
[Windows.Forms.Application]::EnableVisualStyles()
$owner = New-Object Windows.Forms.Form -Property @{TopMost=$true; ShowInTaskbar=$false; StartPosition='CenterScreen'; Opacity=0; Width=1; Height=1}
$owner.Show(); $owner.Activate()
if ($env:EC_KIND -eq 'files') {
  $d = New-Object Windows.Forms.OpenFileDialog
  $d.Multiselect = $true; $d.Filter = $env:EC_FILTER; $d.Title = $env:EC_TITLE
  if ($d.ShowDialog($owner) -eq 'OK') { $d.FileNames | ForEach-Object { Write-Output $_ } }
} else {
  $d = New-Object Windows.Forms.FolderBrowserDialog
  $d.Description = $env:EC_TITLE; $d.UseDescriptionForTitle = $true
  if ($d.ShowDialog($owner) -eq 'OK') { Write-Output $d.SelectedPath }
}
$owner.Close()
'''


def _tk_dialog(kind, title="", filetypes=None, **_):
    flt = "|".join(f"{label}|{pats.replace(' ', ';')}" for label, pats in (filetypes or [("All files", "*.*")]))
    env = dict(os.environ, EC_KIND=kind, EC_TITLE=title, EC_FILTER=flt)
    with CORE.dialog_lock:
        ps = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
        done = subprocess.run([ps, "-NoProfile", "-STA", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", _DIALOG_SCRIPT],
                              env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              creationflags=0x08000000)               # no black console window
    lines = [x.strip() for x in done.stdout.splitlines() if x.strip()]
    return lines if kind == "files" else (lines[0] if lines else "")


# ---------------------------------------------------------------------------
# PART 9: The little server that the page talks to (only reachable from this computer)
# ---------------------------------------------------------------------------
STATIC = {"/app.js": ("app.js", "text/javascript"), "/clawd_frames.js": ("clawd_frames.js", "text/javascript")}


class Handler(BaseHTTPRequestHandler):
    server_version = "EbookConverter"

    def log_message(self, *args):      # keep quiet
        pass

    # ---- helpers ----
    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def _host_ok(self):
        # Refuse requests that were not addressed to our own local address (protects against web tricks)
        return self.headers.get("Host", "") in (f"127.0.0.1:{CORE.port}", f"localhost:{CORE.port}")

    def _token_ok(self):
        return secrets.compare_digest(self.headers.get("X-Token", ""), CORE.token)

    def _json_body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}") if n else {}

    def _file(self, path, ctype):
        try:
            with open(path, "rb") as f:
                self._send(200, f.read(), ctype)
        except OSError:
            self._send(404, {"error": "not found"})

    # ---- GET: the page and its files ----
    def do_GET(self):
        if not self._host_ok():
            return self._send(403, {"error": "forbidden"})
        url = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(url.query)
        if url.path == "/":
            if q.get("t", [""])[0] != CORE.token:
                return self._send(403, {"error": "forbidden"})
            html = open(os.path.join(UI_DIR, "index.html"), encoding="utf-8").read()
            return self._send(200, html.replace("__TOKEN__", CORE.token).encode("utf-8"), "text/html; charset=utf-8")
        if url.path in STATIC:
            name, ctype = STATIC[url.path]
            return self._file(os.path.join(UI_DIR, name), ctype)
        if url.path == "/favicon.ico":
            return self._file(os.path.join(APP_DIR, "ebook_converter.ico"), "image/x-icon")
        if url.path == "/icon.png":
            return self._file(os.path.join(APP_DIR, "icon_preview.png"), "image/png")
        if not url.path.startswith("/api/") or not self._token_ok():
            return self._send(403, {"error": "forbidden"})
        if url.path == "/api/ping":
            CORE.last_ping, CORE.pinged = time.time(), True
            busy = any(j.state == "running" for j in list(CORE.jobs.values()))
            return self._send(200, {"ok": True, "busy": busy})
        if url.path == "/api/job":
            job = CORE.jobs.get(q.get("id", [""])[0])
            if not job:
                return self._send(404, {"error": "unknown job"})
            return self._send(200, job.snapshot(int(q.get("since", ["0"])[0])))
        self._send(404, {"error": "not found"})

    # ---- POST: actions ----
    def do_POST(self):
        if not self._host_ok():
            return self._send(403, {"error": "forbidden"})
        url = urllib.parse.urlparse(self.path)
        if url.path == "/api/bye":              # "I was closed" note from the page (it can only send the key in the address)
            if urllib.parse.parse_qs(url.query).get("t", [""])[0] == CORE.token:
                CORE.bye_at = time.time()
                return self._send(200, {"ok": True})
            return self._send(403, {"error": "forbidden"})
        if not self._token_ok():
            return self._send(403, {"error": "forbidden"})
        try:
            if url.path == "/api/upload":
                return self._upload(urllib.parse.parse_qs(url.query))
            body = self._json_body()
            handler = {
                "/api/state": self._state, "/api/recheck": self._recheck, "/api/choose_files": self._choose_files,
                "/api/choose_folder": self._choose_folder, "/api/convert": self._convert, "/api/cancel": self._cancel,
                "/api/show": self._show, "/api/get_calibre": self._get_calibre, "/api/forget": self._forget,
            }.get(url.path)
            if not handler:
                return self._send(404, {"error": "not found"})
            self._send(200, handler(body))
        except Exception as e:
            self._send(500, {"error": f"{type(e).__name__}: {e}"})

    def _state(self, _):
        # answers at once; the version number appears a moment later, when the background look-up is done
        CORE.last_ping, CORE.pinged = time.time(), True        # a page that just loaded counts as "alive"
        return {"calibre": bool(CORE.ebook_convert), "version": CORE.version or None,
                "docs_out": CORE.docs_out, "marker": marker_available(), "ai_allowed": AI_READER_ALLOWED,
                "edge": bool(find_browser())}          # Edge makes the fast PDFs (Auto); without it only Calibre is used

    def _recheck(self, _):
        CORE.ebook_convert = find_ebook_convert()
        CORE.look_up_version()
        return self._state(_)

    def _get_calibre(self, _):
        webbrowser.open(CALIBRE_URL)               # always the official download page
        return {"ok": True}

    def _choose_files(self, b):
        mode, in_fmt = int(b.get("mode", 1)), str(b.get("in_fmt", ""))
        paths = _tk_dialog("files", title="Choose files", filetypes=_filetypes(mode, in_fmt))
        return {"files": [CORE.register(os.path.normpath(p)) for p in paths]}

    def _choose_folder(self, _):
        folder = _tk_dialog("folder", title="Choose output folder")
        return {"folder": os.path.normpath(folder) if folder else None}

    def _upload(self, q):
        """Dropped files: the browser cannot tell us where they live, so we receive a copy
        (locally, never over the internet) into a temporary folder."""
        name = os.path.basename(urllib.parse.unquote(q.get("name", ["file"])[0])) or "file"
        name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name)
        size = int(self.headers.get("Content-Length") or 0)
        if size > MAX_UPLOAD_BYTES:
            return self._send(413, {"error": "That file is larger than 2 GB."})
        folder = os.path.join(CORE.staging(), uuid.uuid4().hex[:8])
        os.makedirs(folder)
        dest = os.path.join(folder, name)
        left = size
        with open(dest, "wb") as f:
            while left > 0:
                chunk = self.rfile.read(min(1 << 20, left))
                if not chunk:
                    break
                f.write(chunk)
                left -= len(chunk)
        self._send(200, CORE.register(dest, staged=True))

    def _forget(self, b):
        for fid in b.get("ids", []):
            CORE.files.pop(fid, None)
        return {"ok": True}

    def _convert(self, b):
        if not CORE.ebook_convert:
            return {"error": "Calibre was not found."}
        items = [CORE.files[i] for i in b.get("ids", []) if i in CORE.files]
        if not items:
            return {"error": "No files."}
        mode = int(b.get("mode", 1))
        in_fmt = str(b.get("in_fmt", "")).lower() if str(b.get("in_fmt", "")).lower() in INPUT_FORMATS else ""
        out_fmt = "pdf" if mode == 1 else str(b.get("out_fmt", "")).lower()
        if mode != 1 and out_fmt not in OUTPUT_FORMATS:
            return {"error": "Unknown output format."}
        folder = b.get("folder") or None
        if folder and not os.path.isdir(folder):
            return {"error": "The output folder does not exist."}
        engine = str(b.get("engine", "auto"))
        engine = engine if engine in ("auto", "calibre", "ai") else "auto"
        job = Job(items, mode, in_fmt, out_fmt, folder, engine)
        jid = uuid.uuid4().hex[:10]
        CORE.jobs[jid] = job
        threading.Thread(target=job.run, daemon=True).start()
        return {"job": jid}

    def _cancel(self, b):
        job = CORE.jobs.get(b.get("job", ""))
        if job:
            job.cancel.set()
        return {"ok": True}

    def _show(self, b):                                           # (see bring_folder_to_front below)
        path = os.path.normcase(os.path.normpath(str(b.get("path", ""))))
        if path in CORE.saved and os.path.exists(path):          # only files WE created can be shown
            subprocess.Popen(f'explorer /select,"{path}"')
            threading.Thread(target=bring_folder_to_front, args=(os.path.basename(os.path.dirname(path)),), daemon=True).start()
            return {"ok": True}
        return {"error": "That file is not available."}


# ---------------------------------------------------------------------------
# PART 10: Opening the window and keeping the program alive while it is open
# ---------------------------------------------------------------------------
def find_browser():
    """Edge comes with Windows 11. Chrome works too. Returns a path or None."""
    for p in (os.path.join(os.environ.get("ProgramFiles(x86)", ""), "Microsoft", "Edge", "Application", "msedge.exe"),
              os.path.join(os.environ.get("ProgramFiles", ""), "Microsoft", "Edge", "Application", "msedge.exe"),
              os.path.join(os.environ.get("ProgramFiles", ""), "Google", "Chrome", "Application", "chrome.exe"),
              os.path.join(os.environ.get("ProgramFiles(x86)", ""), "Google", "Chrome", "Application", "chrome.exe")):
        if os.path.isfile(p):
            return p
    return None


def open_window(url):
    """Show the page in an app-style window (no address bar). Returns the process, or None."""
    exe = find_browser()
    if not exe:
        webbrowser.open(url)                 # fallback: normal browser tab
        return None
    profile = os.path.join(DATA_DIR, "profile")     # its own private profile, so it never mixes with your browsing
    os.makedirs(profile, exist_ok=True)
    return subprocess.Popen([exe, f"--app={url}", f"--user-data-dir={profile}", "--window-size=1240,900",
                             "--no-first-run", "--no-default-browser-check", "--disable-features=Translate",
                             "--disable-background-mode"])        # no hidden Edge left running after you close the window


def bring_folder_to_front(folder_name):
    """Windows often opens the folder window BEHIND our app. Find it by its title and lift it to the front."""
    try:
        u = ctypes.windll.user32
        found = []
        EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

        def look(hwnd, _):
            if u.IsWindowVisible(hwnd):
                cls = ctypes.create_unicode_buffer(64)
                u.GetClassNameW(hwnd, cls, 64)
                if cls.value == "CabinetWClass":                 # a File Explorer window
                    buf = ctypes.create_unicode_buffer(512)
                    u.GetWindowTextW(hwnd, buf, 512)
                    if buf.value.lower().startswith(folder_name.lower()) or not folder_name:
                        found.append(hwnd)
            return True

        for _ in range(30):                                       # wait up to ~4 seconds for it to appear
            time.sleep(0.15)
            found.clear()
            u.EnumWindows(EnumProc(look), 0)
            if found:
                break
        if not found:
            return
        time.sleep(0.2)
        hwnd = found[0]
        if u.IsIconic(hwnd):
            u.ShowWindow(hwnd, 9)                                 # restore if minimised
        u.keybd_event(0x12, 0, 0, 0)                              # tapping Alt lets us change the front window
        u.keybd_event(0x12, 0, 2, 0)
        u.SetForegroundWindow(hwnd)
    except Exception:
        pass                                                      # worst case: the folder opens behind, as before


LOCK_FILE = os.path.join(DATA_DIR, "running.json")
CODE_STAMP = int(os.path.getmtime(sys.executable if FROZEN else os.path.abspath(__file__)))     # changes whenever this file is updated


def existing_instance():
    """If the app is already running, return (port, token) so we can open another window on it."""
    try:
        info = json.load(open(LOCK_FILE, encoding="utf-8"))
        req = urllib.request.Request(f"http://127.0.0.1:{info['port']}/api/ping", headers={"X-Token": info["token"]})
        with urllib.request.urlopen(req, timeout=2) as r:
            reply = json.loads(r.read().decode("utf-8"))
    except Exception:
        return None
    # An older copy of this program (started before the code was updated) must not be reused:
    # it would miss new features. Replace it, but never while it is converting something.
    if info.get("stamp") != CODE_STAMP and not reply.get("busy") and info.get("pid"):
        try:
            subprocess.run(["taskkill", "/PID", str(int(info["pid"])), "/F"], capture_output=True, timeout=10,
                           creationflags=NO_WINDOW)          # no black console window flashing

            time.sleep(1)
        except Exception:
            return info["port"], info["token"]
        return None
    return info["port"], info["token"]


def cleanup():
    try:
        os.remove(LOCK_FILE)
    except OSError:
        pass
    if CORE.stage_dir:
        shutil.rmtree(CORE.stage_dir, ignore_errors=True)    # delete temporary copies of dropped files


def main():
    try:                                    # ask Windows for sharp file windows
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    os.makedirs(DATA_DIR, exist_ok=True)

    found = existing_instance()             # already open? just show another window on it
    if found:
        open_window(f"http://127.0.0.1:{found[0]}/?t={found[1]}")
        return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)   # port 0 = Windows picks a free port
    server.daemon_threads = True
    CORE.port = server.server_address[1]
    json.dump({"port": CORE.port, "token": CORE.token, "pid": os.getpid(), "stamp": CODE_STAMP}, open(LOCK_FILE, "w", encoding="utf-8"))
    atexit.register(cleanup)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    started = time.time()
    proc = open_window(f"http://127.0.0.1:{CORE.port}/?t={CORE.token}")

    # Stay alive while a window is open. When the last window closes, stop everything.
    # Three signals, any one is enough:
    #   1. the page says "bye" when it is closed, and no other window pings within 10 seconds
    #   2. the Edge process we started ended after a normal visit (not an instant hand-off to an older Edge)
    #   3. nobody has pinged for a long time
    while True:
        time.sleep(1)
        busy = any(j.state == "running" for j in list(CORE.jobs.values()))
        if busy:
            continue
        now = time.time()
        if CORE.bye_at and now - CORE.bye_at > 10 and CORE.last_ping < CORE.bye_at:
            break
        if proc is not None and proc.poll() is not None and now - started > 20 and CORE.last_ping < now - 20:
            break
        silent = now - CORE.last_ping
        if (CORE.pinged and silent > 120) or (not CORE.pinged and now - started > 120):
            break
    server.shutdown()


def write_note(text):
    """pythonw has no console, so problems would be silent. Leave a readable note in your home folder."""
    try:
        log_dir = os.path.join(os.path.expanduser("~"), "EbookConverterData")
        os.makedirs(log_dir, exist_ok=True)
        with open(os.path.join(log_dir, "last_run.log"), "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + text + "\n")
    except Exception:
        pass


if __name__ == "__main__":
    write_note(f"start  python={sys.executable}  appdir={APP_DIR}  data={DATA_DIR}")
    try:
        main()
        write_note("finished normally")
    except BaseException:
        import traceback
        write_note("CRASH\n" + traceback.format_exc())
        raise
