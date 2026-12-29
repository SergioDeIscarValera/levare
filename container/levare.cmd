@echo off
rem Levare out of a container, as if it were installed: for the console and the PowerShell of Windows.
rem It sees this folder and what is in it, so tell it of its files from here, and with / between names.
setlocal
if not defined LEVARE_IMAGE set "LEVARE_IMAGE=ghcr.io/sergiodeiscarvalera/levare:latest"
if not defined LEVARE_ENGINE set "LEVARE_ENGINE=docker"
if not defined LEVARE_VOLUME set "LEVARE_VOLUME=levare"
rem Only what downloads has a network: a score is a program, and somebody else may have written it.
set "network=none"
if /i "%~1"=="setup" set "network=bridge"
if /i "%~1"=="sounds" set "network=bridge"
"%LEVARE_ENGINE%" run --rm -i --network %network% --cap-drop ALL --security-opt no-new-privileges ^
    -e LEVARE_WORKERS -v "%LEVARE_VOLUME%:/levare" -v "%CD%:/work" "%LEVARE_IMAGE%" %*
