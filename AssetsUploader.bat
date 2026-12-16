@echo off
setlocal
pushd "%~dp0" || exit /b 1
python -B -m assetsuploader %*
set "ASSETSUPLOADER_EXIT=%errorlevel%"
popd
exit /b %ASSETSUPLOADER_EXIT%
