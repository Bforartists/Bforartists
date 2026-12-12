@echo off
rem SPDX-FileCopyrightText: 2026 Bforartists Authors
rem
rem SPDX-License-Identifier: GPL-2.0-or-later
rem REVIEW build of puppet_native.pyd: same compiler and flags as step1\scripts\build_module.bat, output only inside review\.
rem usage: build_rvs.bat <variant: default|checked> <src dir> <out name>
rem   default = /O2 /DNDEBUG (the builder's default)   checked = /O2 without NDEBUG (Eigen asserts on), as the builder's "checked"
setlocal
set V=%1
set SRC=%2
set NAME=%3
if "%VCVARS64%"=="" (echo set VCVARS64 to the full path of vcvars64.bat & exit /b 1)
if "%BFA_SRC%"=="" (echo set BFA_SRC to the Bforartists source folder & exit /b 1)
call "%VCVARS64%" >nul
set R=%~dp0..
set PY=%BFA_SRC%\lib\windows_x64\python\313
set EIG=%BFA_SRC%\lib\windows_x64\eigen\include\eigen3
set OUT=%R%\build\%NAME%
set OBJ=%R%\work\obj\%NAME%
if not exist %OUT% mkdir %OUT%
if not exist %OBJ% mkdir %OBJ%
set FLAGS=/nologo /std:c++17 /O2 /EHsc /W3 /LD /DNDEBUG /DEIGEN_DONT_PARALLELIZE
if "%V%"=="checked" set FLAGS=/nologo /std:c++17 /O2 /EHsc /W3 /LD /DEIGEN_DONT_PARALLELIZE /FI%R%\scripts\rvs_assert.h
set DEFS=/DPUPPET_NATIVE_BUILD=\"rvs_%NAME%\"
cl %FLAGS% %DEFS% /I %PY%\include /I %EIG% /I %SRC% %SRC%\puppet_native.cpp /Fo%OBJ%\ /Fe%OUT%\puppet_native.pyd /link /LIBPATH:%PY%\libs /INCREMENTAL:NO
exit /b %ERRORLEVEL%
