# Foldy Ebook Converter

A free, offline Windows app that turns ebooks into PDFs, and PDFs back into ebooks, with Foldy, a little pixel folder, keeping you company.

**Requires [Calibre](https://calibre-ebook.com/download_windows) (free) and Microsoft Edge (included with Windows).**

## What it does
- **Any → PDF**: AZW3, EPUB, FB2, MOBI, TXT and RTF to PDF. The format is detected for you.
- **PDF → Other**: PDF to EPUB, MOBI, AZW3, FB2, TXT, RTF, DOCX or HTMLZ.
- **Custom**: choose both the starting and the final format.
- **Fast route**: Calibre turns the book into one web page and Edge prints it to PDF, about 10 times faster than Calibre alone. If that fails, Calibre's own PDF maker takes over by itself.
- Drop many files at once. Existing files are never overwritten. Copy-protected (DRM) books are reported, never unlocked.
- Navy or Charcoal colours, light or dark theme, and a Calm mode that stops all movement.

## Privacy
Everything happens on your computer. Nothing is uploaded, collected or tracked. See the [privacy policy](docs/privacy.html).

## How it is built
- `ebook_to_pdf.py`: the program. A small web server that only listens on 127.0.0.1, protected by a fresh key at every start, plus the Calibre and Edge logic.
- `ui/`: the window (HTML + JavaScript), shown in an Edge app window. Foldy is drawn from pixel rectangles in `app.js`.
- `runtime/`: the official, signed embeddable Python 3.12 from python.org. It is not stored in this repository; see below.
- `store/`: builds the Microsoft Store package (`build_store_package.ps1`), plus the Store texts and screenshots.

To run it from source, download the "Windows embeddable package (64-bit)" of Python 3.12 from python.org, unzip it into `runtime\`, add a line `..` to `runtime\python312._pth`, then run `runtime\pythonw.exe ebook_to_pdf.py`.

## Licence
MIT. See [LICENSE](LICENSE). Calibre (GPL v3) and Microsoft Edge are separate programs installed by the user, and they are not part of this project.
