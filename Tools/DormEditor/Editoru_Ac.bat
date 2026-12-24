@echo off
rem G-129: opens the dorm island editor in the browser
title Kogus adasi editoru
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0server.ps1" -Open
