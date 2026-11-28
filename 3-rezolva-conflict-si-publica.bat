@echo off
chcp 65001 >nul
REM Rezolva conflictul de la publicare (docs/ generat) si trimite site-ul pe GitHub.
cd /d "%~dp0"

echo Pasul 1/3 - Folosim versiunea noastra regenerata pentru docs\ ...
git checkout HEAD -- docs
if errorlevel 1 goto eroare

git diff --name-only --diff-filter=U > "%TEMP%\nic_unmerged.txt"
for %%A in ("%TEMP%\nic_unmerged.txt") do if %%~zA GTR 0 (
    echo.
    echo Mai sunt fisiere in conflict:
    type "%TEMP%\nic_unmerged.txt"
    goto eroare
)

echo.
echo Pasul 2/3 - Salvam rezolvarea (commit)...
git commit --no-edit
if errorlevel 1 goto eroare

echo.
echo Pasul 3/3 - Trimitem pe GitHub (push)...
git push
if errorlevel 1 goto eroare

echo.
echo ============================================================
echo  GATA. Site-ul se actualizeaza pe asociatianicolaus.ro in
echo  1-2 minute. Spune-i lui Claude "am publicat" ca sa verifice.
echo ============================================================
pause
exit /b 0

:eroare
echo.
echo ============================================================
echo  A aparut o eroare - NU s-a trimis nimic. Fa o captura cu
echo  mesajul de mai sus si trimite-o lui Claude.
echo ============================================================
pause
exit /b 1
