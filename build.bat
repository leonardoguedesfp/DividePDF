@echo off
echo === Divisor de PDF - Build ===
echo.

echo Instalando dependencias...
pip install -r requirements.txt

echo.
echo Executando testes...
python -m pytest tests/ -v
if %ERRORLEVEL% neq 0 (
    echo.
    echo ERRO: Testes falharam. Build cancelado.
    pause
    exit /b 1
)

echo.
echo Gerando executavel...
pyinstaller --onefile --windowed --name "DivisorPDF" --hidden-import pikepdf main.py

echo.
echo Build concluido! Executavel em: dist\DivisorPDF.exe
pause
