"""Exporta site-ul Flask ca fisiere HTML statice, pentru GitHub Pages.

De ce exista acest script: gazduirea Romarg/pandapc.ro nu suporta Python (doar
PHP), asa ca site-ul public nu poate rula Flask live acolo. Solutia: Bogdan
continua sa lucreze exact ca acum, local, cu Flask + /admin ca sa adauge
poze/articole -- iar acest script "inghiata" rezultatul in fisiere HTML pure,
gata de urcat pe GitHub Pages (gratuit, suporta orice tip de continut static).

Rulare:  python scripts/export_static.py
Rezultat: folderul docs/ , gata de "git add . && git commit && git push".
(docs/ nu e intamplator -- e folderul pe care GitHub Pages il poate servi
direct din branch-ul main, fara pasi suplimentari de configurare/CI.)

IMPORTANT inainte de prima publicare: completeaza FORMSPREE_ID mai jos cu
ID-ul real, dupa ce Bogdan isi face cont gratuit pe https://formspree.io si
creeaza un formular nou (Settings -> ai un URL de forma
https://formspree.io/f/xxxxabcd -- partea de dupa /f/ e ID-ul).
"""
import filecmp
import os
import shutil
import stat
import sys
import tempfile
import time
from pathlib import Path

SITE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SITE_DIR))

# ID real de la formspree.io (formularul "Contact asociatianicolaus.ro", proiectul
# "Asociația Nicolaus" din contul lui Bogdan) -- completat 13 sept 2026.
FORMSPREE_ID = "mzeblapg"

# Domeniul pentru fisierul CNAME (necesar de GitHub Pages ca sa stie ce domeniu
# propriu sa serveasca). Lasa gol ("") daca inca nu vrei sa legi domeniul.
DOMENIU = "asociatianicolaus.ro"

DOCS_DIR = SITE_DIR / "docs"   # folderul real, servit de GitHub Pages
DIST_DIR = DOCS_DIR            # in main() devine un folder temporar, in afara OneDrive

# rute publice simple: (ruta_flask, nume_folder_in_dist)
# "" inseamna radacina (index.html chiar in dist/)
RUTE = [
    ("/", ""),
    ("/proiectul", "proiectul"),
    ("/jurnal-de-santier", "jurnal-de-santier"),
    ("/galerie", "galerie"),
    ("/cum-ajuti", "cum-ajuti"),
    ("/parteneri", "parteneri"),
    ("/transparenta", "transparenta"),
    ("/confidentialitate", "confidentialitate"),
    ("/cookies", "cookies"),
]


def scrie_pagina(continut_html, folder_relativ):
    tinta = DIST_DIR if not folder_relativ else DIST_DIR / folder_relativ
    tinta.mkdir(parents=True, exist_ok=True)
    (tinta / "index.html").write_text(continut_html, encoding="utf-8")


def _incearca(actiune, cale, incercari=5):
    """Ruleaza actiune(cale); pe Windows (OneDrive/Explorer/antivirus) un fisier sau
    folder poate fi blocat cateva secunde -- reincercam inainte sa renuntam."""
    for i in range(incercari):
        try:
            actiune(cale)
            return True
        except FileNotFoundError:
            return True
        except PermissionError:
            try:
                os.chmod(cale, stat.S_IWRITE)  # scoate atributul read-only, daca exista
            except OSError:
                pass
            time.sleep(0.6)
    return False


def curata_dist():
    """Goleste docs/ fara sa depinda de stergerea folderelor insele.

    Inainte foloseam shutil.rmtree(docs), care se oprea cu "Access is denied" cand
    Windows tinea blocat un folder gol (ex. docs/confidentialitate). Acum stergem
    fisierele (care conteaza) si incercam sa stergem si folderele, dar un folder gol
    ramas nu mai opreste exportul -- git oricum nu urmareste foldere goale.
    """
    if not DIST_DIR.exists():
        return
    cai = sorted(DIST_DIR.rglob("*"), key=lambda c: len(c.parts), reverse=True)
    for c in cai:
        if c.is_dir() and not c.is_symlink():
            continue
        if not _incearca(os.unlink, c):
            raise PermissionError(f"Nu pot sterge fisierul {c} (blocat de alt program?)")
    ramase = []
    for c in cai:
        if c.is_dir() and not c.is_symlink() and not _incearca(os.rmdir, c):
            ramase.append(c)
    if ramase:
        print(f"Nota: {len(ramase)} folder(e) gol(e) nu au putut fi sterse (nu afecteaza publicarea).")


def _scrie_sigur(sursa, dest, incercari=8):
    """Scrie un fisier fara sa-l deschida pe cel vechi pentru scriere (0.3.6).

    In OneDrive, open(dest, 'wb') pe un fisier existent poate da
    "[Errno 9] Bad file descriptor" sau "Access is denied" cat timp fisierul e
    sincronizat. Scriem intai o copie alaturi (.nou) si apoi o punem in locul celui
    vechi cu os.replace; daca nici asa nu merge, stergem vechiul si redenumim.
    Reincercam cateva secunde, pentru orice eroare de sistem (nu doar PermissionError)."""
    nou = dest.with_name(dest.name + ".nou")
    ultima = None
    for _ in range(incercari):
        try:
            shutil.copyfile(sursa, nou)
            try:
                os.replace(nou, dest)
            except OSError:
                if dest.exists():
                    os.chmod(dest, stat.S_IWRITE)
                    os.unlink(dest)
                os.rename(nou, dest)
            return
        except OSError as e:
            ultima = e
            time.sleep(0.8)
    try:
        nou.unlink()
    except OSError:
        pass
    raise ultima


def sincronizeaza(sursa, tinta):
    """Aduce docs/ la zi fara sa-l stearga in intregime (0.3.6).

    Inainte, exportul golea tot docs/ si scria totul din nou. In OneDrive, un fisier
    nemodificat (ex. sigla unui partener) putea fi blocat de sincronizare, iar
    exportul se oprea. Acum: copiem doar fisierele noi sau schimbate, nu atingem ce e
    identic, iar fisierele vechi care nu mai exista in export le stergem doar daca se
    poate -- un fisier blocat devine avertisment, nu eroare."""
    copiate = sterse = 0
    blocate = []
    for f in sorted(p for p in sursa.rglob("*") if p.is_file()):
        rel = f.relative_to(sursa)
        dest = tinta / rel
        if dest.exists() and filecmp.cmp(f, dest, shallow=False):
            continue  # identic -- nu-l atingem
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            _scrie_sigur(f, dest)
        except OSError as e:
            raise OSError(
                f"Nu pot scrie {dest}\n   Motiv: {e}\n"
                "   Probabil OneDrive tine fisierul ocupat. Asteapta sa termine sincronizarea\n"
                "   (iconita din bara de jos) si reincearca. Ajuta mult: click dreapta pe folderul\n"
                "   site-ului -> 'Pastreaza intotdeauna pe acest dispozitiv'.") from e
        copiate += 1
    for d in sorted((p for p in tinta.rglob("*") if p.is_file()), reverse=True):
        if not (sursa / d.relative_to(tinta)).exists():
            if _incearca(os.unlink, d):
                sterse += 1
            else:
                blocate.append(d)
    for d in sorted((p for p in tinta.rglob("*") if p.is_dir()), key=lambda c: len(c.parts), reverse=True):
        try:
            d.rmdir()  # reuseste doar daca folderul e gol
        except OSError:
            pass
    print(f"OK  docs/ sincronizat: {copiate} fisier(e) noi/schimbate, {sterse} sters(e)")
    for b in blocate:
        print(f"Nota: nu am putut sterge fisierul vechi {b} -- sterge-l manual daca nu mai e nevoie de el.")


def main():
    import app as appmod  # importa aplicatia Flask reala, cu toate rutele si contextul ei

    # 0.3.6: generam intai intr-un folder temporar (in %TEMP%, in afara OneDrive),
    # apoi sincronizam cu docs/ -- vezi sincronizeaza()
    global DIST_DIR
    temporar = Path(tempfile.mkdtemp(prefix="nicolaus_export_"))
    DIST_DIR = temporar

    client = appmod.app.test_client()

    esuate = []
    for ruta, folder in RUTE:
        r = client.get(ruta)
        if r.status_code != 200:
            esuate.append((ruta, r.status_code))
            continue
        scrie_pagina(r.get_data(as_text=True), folder)
        print(f"OK  {ruta:28s} -> {'index.html' if not folder else folder + '/index.html'}")

    # pagina de contact -- varianta statica, randata direct (nu prin ruta /contact,
    # care presupune un server Flask ce nu va mai exista pe gazduire)
    if FORMSPREE_ID == "PUNE_AICI_ID_FORMSPREE":
        print("\n⚠️  ATENTIE: FORMSPREE_ID nu e completat inca -- formularul de contact")
        print("   nu va trimite nimic pana nu pui ID-ul real in scripts/export_static.py.\n")
    with appmod.app.test_request_context("/contact"):
        from flask import render_template
        continut = render_template("contact_static.html", formspree_id=FORMSPREE_ID)
    scrie_pagina(continut, "contact")
    print(f"OK  /contact (static)          -> contact/index.html")

    # 404 -- GitHub Pages foloseste automat un fisier 404.html din radacina
    with appmod.app.test_request_context("/pagina-inexistenta"):
        from flask import render_template
        continut_404 = render_template("404.html")
    (DIST_DIR / "404.html").write_text(continut_404, encoding="utf-8")
    print("OK  404                        -> 404.html")

    # fisierele statice (css/js/img)
    static_sursa = SITE_DIR / "static"
    static_tinta = DIST_DIR / "static"
    if static_sursa.exists():
        shutil.copytree(static_sursa, static_tinta, dirs_exist_ok=True)
        print(f"OK  static/ copiat ({sum(1 for _ in static_tinta.rglob('*') if _.is_file())} fisiere)")

    # favicon.ico -- trebuie in radacina site-ului (nu doar in /static/), pentru ca
    # multe browsere/unelte cauta /favicon.ico direct, ignorand <link rel="icon">
    favicon_sursa = static_sursa / "favicon.ico"
    if favicon_sursa.exists():
        shutil.copy2(favicon_sursa, DIST_DIR / "favicon.ico")
        print("OK  favicon.ico -> radacina site-ului")

    # .nojekyll -- ii spune lui GitHub Pages sa nu proceseze fisierele ca Jekyll
    (DIST_DIR / ".nojekyll").write_text("", encoding="utf-8")

    # CNAME -- necesar pentru domeniul propriu pe GitHub Pages
    if DOMENIU:
        (DIST_DIR / "CNAME").write_text(DOMENIU + "\n", encoding="utf-8")
        print(f"OK  CNAME -> {DOMENIU}")

    if esuate:
        print("\n‼️  Rute care NU s-au exportat corect:")
        for ruta, cod in esuate:
            print(f"   {ruta} -> HTTP {cod}")
        shutil.rmtree(temporar, ignore_errors=True)
        sys.exit(1)

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    sincronizeaza(temporar, DOCS_DIR)
    shutil.rmtree(temporar, ignore_errors=True)

    print(f"\nGata. Fisierele sunt in {DOCS_DIR}")
    print("Urmatorul pas: git add . && git commit -m \"...\" && git push")


if __name__ == "__main__":
    main()
